from django.contrib.auth import authenticate,login,logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.shortcuts import render,redirect
from rest_framework.views import APIView
from django.conf import settings
from .models import Wallet
import re
from django.db import transaction
from rest_framework.authentication import SessionAuthentication
from .models import Wallet, Payment, UtilityPayment

from rest_framework.response import Response
from rest_framework import status
from .models import Payment
from .serailizers import PaymentSerializer
import uuid
import razorpay
from rest_framework.authentication import SessionAuthentication


def login_view(request):
    if request.method == 'POST':
        user=authenticate(
            request,
            username=request.POST.get('username'),
            password=request.POST.get('password'),
        )
        if user is not None:
            login(request, user)
            return redirect('/')
        return render(request,'login.html', {'error': 'Username ya password galat hai'})
    return render(request, 'login.html')
 
def signup_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password','')
        if User.objects.filter(username=username).exists():
            return render(request, 'login.html', {'error': 'Ye username pehle se hai'})
        user = User.objects.create_user(username=username, password=password)
        login(request,user)
        return redirect('/')
    return redirect('/login/')
             
def logout_view(request):
    logout(request)
    return redirect('login')
@login_required(login_url='/login')
def home(request):
  return render(request,'index.html')
class CsrfExemptSessionAuthentication(SessionAuthentication):
  def enforce_csrf(self, request):
    return
class InitiatePaymentView(APIView):
     authentication_classes = [CsrfExemptSessionAuthentication]
     def post(self, request):
       if not request.user.is_authenticated:
          return Response({"error": "Please login first"}, status=status.HTTP_401_UNAUTHORIZED)
       amount = request.data.get('amount')
       if not amount:
           return Response({"error": "Amount dena zaroori hai"}, status=status.HTTP_400_BAD_REQUEST)
       try:
          amt_float = float(amount)
          client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
          razorpay_order = client.order.create({
             "amount": int(amt_float * 100),
             "currency": "INR",
             "payment_capture":1
           })
          Payment.objects.create(
              user=request.user,
              order_id=razorpay_order['id'],
              amount=amt_float,
              status="Pending"
             
           )
          return Response({
                "order_id": razorpay_order['id'],
                "amount": amt_float,
                "key_id": settings.RAZORPAY_KEY_ID}, status=status.HTTP_200_OK)
       except Exception as e:
           return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)  
      

class VerifyPaymentView(APIView):
    authentication_classes=[CsrfExemptSessionAuthentication]
    def post(self, request):
        if not request.user.is_authenticated:
          return Response({"error": "Unauthorised"}, status=status.HTTP_401_UNAUTHORIZED)
        order_id = request.data.get('order_id')
        payment_id = request.data.get('payment_id')
        signature = request.data.get('razorpay_signature')
     
       
        try:
          client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
          client.utility.verify_payment_signature({
             'razorpay_order_id' : order_id,
             'razorpay_order_id': payment_id,
             'razorpay_signature': signature
          })
          with transaction.atomic():
             payment = Payment.objects.get(order_id=order_id, user=request.user)
             payment.status = "Success"
             payment.save()
             
             wallet, _ = Wallet.objects.get_or_create(user=request.user)
             wallet.balance += float(payment.amount)
             wallet.save()
             
             return Response({"message": "Payment verified successfully"}, status=status.HTTP_200_OK)
        except Exception as e:
             return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
        
        
class PaymentHistoryView(APIView):
  authentication_classes = [CsrfExemptSessionAuthentication]
  
  
  def get(self, request):
      if not request.user.is_authenticated:
        return Response({
             "balance":0,
             "upi_id": "guest@bharatpay",
             "phone_number": "Not set",
             "transactions":[]
        },status=status.HTTP_200_OK
          )
      wallet, _ = Wallet.objects.get_or_create(user=request.user)
      payments= Payment.objects.filter(user=request.user).order_by('-created_at').values('order_id', 'amount', 'status')
      return Response({
          "balance": round(wallet.balance,2),
          "upi_id": wallet.upi_id,
          "phone_number": wallet.phone_number,
          "transactions": list(payments)
        
      }, status=status.HTTP_200_OK)  
      

class TransferMoneyView(APIView):
  authentication_classes = [CsrfExemptSessionAuthentication]
  def post(self, request):
      if not request.user.is_authenticated:
         return Response ({"error": "Please login first"}, status=status.HTTP_401_UNAUTHORISED )     
      receiver_upi = request.data.get('upi_id' ,'').strip().lower()
      amount = request.data.get('amount')
      pin = request.data.get('pin', '').strip()
    
      if not receiver_upi or not amount or not pin:
           return Response({"error": "UPI ID, Amount aur 4-digits PIN teeno zaroori hain"}, status=status.HTTP_400_BAD_REQUEST)
      if '@' not in receiver_upi:
          receiver_upi = f"{receiver_upi}@bharatpay"
      
      sender_wallet, _ = Wallet.objects.get_or_create(user=request.user)
      
      if sender_wallet.upi_pin != str(pin):
        return Response({"error": "Galat UPI PIN Transactions radd kar di gayi hai."}, status=status.HTTP_400_BAD_REQUEST)
      
        
      try:
         transfer_amount = float(amount)
         if transfer_amount <= 0:
            return Response({"error": "Khud ko paise nahi bhej sakte!"}, status=status.HTTP_400_BAD_REQUEST)
       
      except ValueError:
        return Response({"error": "Invalid amount"}, status=status.HTTP_400_BAD_REQUEST)
      if sender_wallet.balance < transfer_amount:
       
          return Response({"error": "Wallet mein baance kam hai"}, status=status.HTTP_400_BAD_REQUEST)
      try:
          receiver_wallet = Wallet.objects.get(upi_id=receiver_upi)
          if receiver_wallet.user == request.user:
            return Response({"error": "Khud ko paise nahi bhej sakte"},status=status.HTTP_400_BAD_REQUEST)
          with transaction.atomic():
             sender_wallet.balance -= transfer_amount
             sender_wallet.save()
             receiver_wallet.balance += transfer_amount
             receiver_wallet.save()
         
             Payment.objects.create(
                user=request.user,
                order_id=f"Transfer to {receiver_wallet.upi_id}",
                amount=transfer_amount,
                status="Success"
             )
          return Response({"message": f"Safalta-poorvak Rs{transfer_amount} {receiver_wallet.upi_id } ko bhej diye hain"}, status=status.HTTP_200_OK)
      except wallet.DoesNotExist:
         return Response({"error": f"'{receiver_upi}' naam ki upi id nahi mil rahi hai"}, status=status.HTTP_404_NOT_FOUND)
class UtilityRechargeview(APIView):
  authentication_classes = [CsrfExemptSessionAuthentication]
  
  def post(self,request):
    if not request.user.is_authenticated:
      return Response({"error": "Please login first"}, status=status.HTTP_401_UNAUTHORIZED)
    services_type = request.data.get('service_type')
    operator = request.data.get('operator')
    number = request.data.get('number', '').strip()
    amount = request.data.get('amount')
    pin = request.data.get('pin','').strip()
    if not services_type or  not operator or not number or not amount or not pin:
      return Response({"error":"Saari details aur UPI PIN bharein"}, status=status.HTTP_400_BAD_REQUEST)
    
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    if wallet.upi_pin != str(pin):
      return Response({"error": "Invalid amount"}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
      recharge_amount = float(amount)
    except ValueError:
      return Response({"error":"Wallet mein balance kam hai"}, status=status.HTTP_400_BAD_REQUEST)
    
    with transaction.atomic():
      wallet.balance -= recharge_amount
      wallet.save()
      
      UtilityPayment.objects.create(
        user=request.user, services_type=services_type, operator=operator,
        consumer_number=number, amount=recharge_amount, status="Success"
      )    
      Payment.objects.create(
        user=request.user, order_id=f"{services_type}) ({operator}) - {number}",amount=recharge_amount, status="Success"
      )
    return Response({"message": f"{operator} ({service_type}) ka Rs{recharge_amount} ka payment successfull"}, status=status.HTTP_200_OK)
class AIChatCommandView(APIView):
  authentication_classes = [CsrfExemptSessionAuthentication]
  
  def post(self,request):
      if not request.user.is_authenticated:
         return Response({"reply": "Arre bhai, pehle login to krlo tabhi to kuch kar paunga", "action": "none"}, status=status.HTTP_401_UNAUTHORIZED)
    
      text = request.data.get('message', '').lower().strip()
      wallet, _ = Wallet.objects.get_or_create(user=request.user)
    
      session = request.session
      if any(w in text for w in ['cancel', 'ruk', 'ruko', 'mat karo', 'band karo']):
         if 'pending_tx' in session:
             del sessional ['pending_tx']
             session.modified = True 
         return Response({"reply": "Theek hai bhai, pichhla payment cancel kar diya hai.", "action": "none" }) 
      if session.get('pending_tx'):
          pin_match = re.search(r'\b(\d{4})\b' , text)
          if pin_match:
             entered_pin = pin_match.group(1)
             if wallet.upi_pin != entered_pin:
                 return Response({"reply": "Galat UPI PIN hai bhai Dobara sahi 4-digits PIN bhariye.", "action": "focus_pin"})
        
             tx = session['pending_tx']
             amount = float(tx['amount'])
             if wallet.balance < amount:
                 del session['pending_tx']
                 session.modified = True
                 return Response({"reply": f"Aree bhai, wallet mein balance kam hai aapke pass sirf Rs{wallet.balance} hain.", "action": "none"})
             if tx['tx_type'] == 'transfer':
                 try:
                     receiver_wallet = Wallet.objects.get(upi_id=tx['receiver_upi'])
                     with transaction.atomic():
                          wallet.balance -= amount
                     wallet.save()
                     receiver_wallet.balance += amount
                     receiver_wallet.save()
                     Payment.objects.create(
                         user=request.user,
                         order_id=f"AI Transfer to {receiver_wallet.upi_id}",
                         amount=amount,
                         status="Success"
                     )
                     del session['pending_tx']
                     session.modified = True
                     return Response({
                         "reply": f"PIN verify ho gya hai bhai, Rs{amount} safalta-poorvak { receiver_wallet.upi_id} par bhej diye hain, tension mat lo",
                         "action": "tx_complete"
                     })
                 except Wallet.DoesNotExist:
                     del session['pending_tx']
                     session.modified = True
                     return Response ({"reply": "Bhai receiverki UPI ID nahi mili, transfer radd kar diya hai.", "action": "none" })
             elif tx['tx_type'] == 'utility':
                 with transaction.atomic():
                     wallet.balance -= amount
                     wallet.save()
                     UtilityPayment.objects.create (
                        user=request.user,
                        service_type=tx['service_type'],
                        operator=tx['operator'],
                        consumer_number=tx['number'],
                        amount='amount',
                        status="Success"
      
                     )           
                     Payment.objects.create(
                         user=request.user,
                         order_id=tx['order_label'],
                         amount='amount',
                         status="Success"
                     )
                 del session['pending_tx']
                 session.modified = True 
                 return Response({
                     "reply": f"PIN verify ho chuka hai haan bhai,{tx['operator']} ka Rs{amount} ka kaam saflta-poorvak ho gya hai, bilkul tension mat lo",
                     "action": "tx_complete"
                })  
                     
      if any(w in text  for w in ['mera number', 'apna number', 'default number']) and any(w in text for w in ['save', 'set', ' badal','change', 'update']):
         num_match = re.search(r'\b(\d{10})\b',text)
         if num_match:
            wallet.phone_number = num_match.group(1)
            wallet.save()
            return Response({
                "reply": f" Done bhai  Aapka default mobile numbers {wallet.phone_number} save kar liya hai. Ab 'mere number par recharge kar do' bolne par yahi number use hoga.",
                 "action": "none"
            })
     
              

      if session.get('last_plan_inquiry') and any(w in text for w in ['ye waala','yeh waala', 'ye waala', 'pehla', 'dusra', 'doosra', 'teesra', 'sasta', 'bada', 'mahanga', 'wala kar', 'waala kar','kar de','kr de', 'kar do', 'mere number', 'is number']):
         inq = session['last_plan_inquiry']
         plans = inq['plans']
         selected_amount = float(plans[0])
    
         num_in_text = re.search(r'\b(\d{3})\b' , text)
         if num_in_text and int(num_in_text.group(1)):
          selected_amount = float(num_in_text.group(1)) in plans
         elif any(w in text for w in ['dusra', 'doosra', 'bich', 'secons', '']):
          selected_amount = float(plans[1])
         elif any( w in text for w in ['teesra', 'bada', 'mahanga', 'last']):
          selected_amount = float(plans[2])
       
         operator = inq['operator']        
         service_type = inq['service_type']
    
         custom_phone = re.search(r'\b(\d{10})\b',text)
         if service_type == "Mobile":
            target_number = custom_phone.group(1) if custom_phone else wallet.phone_number
         else:
            target_number = "DTH-SUBSCRIBERS"
         if wallet.balance < selected_amount:
            return Response({
                "reply": f"Arre bhai, {operator} ka Rs{selected_amount} wala plan karne ke liye wallet mein paise kam      hai.  Pehle paise add kar lo",
                "action": "open_add_money"
        
            })  
         session['pending_tx'] = {
             'tx_type' : 'utility',
             'service_type' : service_type,
             'operator': operator,
             'number': target_number,
             'amount': selected_amount,
             'order_label': f'AI {service_type} Recharge ({operator}) - {target_number}'
         }      
         del session['last_plan_inquiry']
    
         session.modified = True
         return Response ({
              "reply": f" Done bhai Aapke number{target_number} par {operator} ka {selected_amount} wala plan set kar diya hai.Bas aap apna 4-digits UPI PIN bhariye,baaki kaam main khud kr lunga",
              "action" : "prepare_utility",
              "prefill": {"service_type": service_type, "operator":operator, "number": target_number, "amount": selected_amount}
        })
      if any(w in text for w in ['kitne ka', 'plan', 'plans','offer', 'pack', 'chal raha', 'chal rha', 'rate']):
          operator = "Jio"
          service_type ="MObile"
          plans = [299, 349 ]
          plan_desc = "Rs299(1.5GB/day,28 din), Rs349 (2GB/day.28din)"
    
          if "airtel" in text:
              operator = "Airtel"
              plans = [299,349]
              plans_desc = "Rs299 (1.5GB/day, 28 din), Rs349(2GB/day, 28din)"    
          elif "vi" in text or "vodafone" in text:
             operator = "Vi"
             plans = [299, 365]
             plan_desc = "Rs299(1GB/day,28 din), Rs365(2BG/day, 28 din)",
          elif any( d in text for d in['dish', 'dth', 'tata']):
             operator = "Tata Play" if "tata" in text else "Dish TV"
             services_type = "DTH"
             plans = [250, 350 , 500]
             plan_desc = "Rs250 (Family Pack), Rs350(HD Sports Pack), aur Rs500 (All Channels Pack)"
      
          session['last_plan_inquiry'] = {
            'service_type': service_type,
            'operator':operator,
            'plans': plans
          }
          session.modified = True
    
          return Response({
              "reply": f"Bhai, abhi{operator} ke sabse best plans chal rahe hai: {plan_desc}. Batao aapke number({wallet.phone_number}) par isme se kon sa waala kar doon",
              "action": "open_recharge"
      
          })      
      match_transfer = re.search(r'(?:send|bhej|pay|transfer)\s+(\d+).*(?:to|ko|par)\s+([a-zA-Z0-9_@.]+)|([a-zA-Z0-9_@.]+)\s+(?:ko|par)\s+(\d+)\s+(?:bhej|send|pay)', text)
      if match_transfer:
          if match_transfer.group(1) and match_transfer.group(2):
              amount = float(match_transfer.group(1))
              rceiver_upi = match_transfer.group(2)
          else:
              receiver_upi = match_transfer.group(3)
              amount = float(match_transfer.group(4))
          if '@' not in receiver_upi:
              receiver_upi = f"{receiver_upi}@bharatpay"
          if wallet.balance < amount:
             return Response({"reply": f"Arre yaar, wallet mein itna balance nahi hai ", "action": "none"})
          try:
             receiver_wallet = Wallet.objects.get(upi_id=receiver_upi)
             if receiver_wallet.user == request.user:
                 return Response({"reply": "Khud ko hi paise bhejoge kya yr", "action": "none"})
             session.modified = True 
             return Response({
               "reply":f"Haan Bhai, {receiver_upi} aur Rs{amount} set kar diya hai Bas aap apna pin bhriye baaki   kaam mein khud kr lunga.",
               "action": "prepare_transfer",
               "prefill":{"upi_id": receiver_upi,"amount":amount}
          })          
          except Wallet.DoesNotExist:
              return Response ({
                      "reply": f"Bhai, '{receiver_upi}' naam ki UPI ID mili hi nahi.","action": "none"})
      match_bill = re.search(r'(?:uppcl|electricity|bijli).*?(\d+).*?(?:uppcl|electricity|bijli)', text)
      if match_bill and any(w in text for w in ['bill','bhr','bhar','pay','jama','kar']):
          amount_str = match_bill.group(1) or match_bill.group(2)
          amount = float(amount_str)
    
          if wallet.balance < amount :
             return Response({"reply": "Arre bhai,itne ka bill bharne ke liye wallet mein paise kam hai.", "action": "open_add_money"})
          session['pending_tx'] = {
              'tx_type' :'utility',
              'service_type':'Electricity',
              'operator': 'UPPCL',
              'number': 'UPPCL-BILL',
              'amount': amount,
              'order_label': 'AI BIll Payment(UPPCL)'
          }                      
          session.modified = True
          return Response({
              "reply": f"Han bhai,UPPCL ka Rs{amount} ka bill form mein bhar diya hai",
              "action":"prepare_utility",
              "prefall": {"service_type": "Electricity", "operator": "UPPCL", "number": "UPPCL-Bill", "amount": amount}
      
          })
      match_dish = re.search(r'(?:dish|dth|tata play|airtel dth|sun direct).*?(\d+)|(\d+).*?(?:dish|dth|tata play)',text)
      if match_dish:
          amount_str = match_dish.group(1) or match_dish.group(2)
          amount = float(amount_str)
          operator = "Dish TV"
          if "tata" in text: opeartor = "Airtel Digital Tv"
          elif "airtel" in text: operator = "Airtel Digital TV"
          elif "sun" in text :operator = "Sun direct"
          if wallet.balance < amount:
             return Response({"reply": f"Bhai, DTH recharge ke liye wallet mein Rs{amount} nahi hain","action": "open_add_money"})
           
          session['pending_tx'] ={
             'tx_type': 'utility',
             'service-type': 'DTH',
             'operator': operator,
             'number': 'DTH-SUBSCRIBER',
             'amount': amount,
          }
          session.modified = True
  
          return  Response ({
          "reply": f"Haan bhai,{operator} ka Rs{amount} ka recharge set kar diya hai.","action": "prepare_utility", "prefill":{"service_type": "DTH","operator": operator, "number": "DTH-SUBSCRIBER", "amount":amount}
          })   
      match_mobile = re.search(r'(?:jio|airtel|vi|bsnl).*?(\d{2,4})', text)
      if match_mobile and any(w in text for w in ['recharge', 'kar', 'kr','bhar','daal']):
         num_match = re.search(r'\b(\d{10})\b', text)
         phone_num = num_match.group(1) if num_match else wallet.phone_number
         all_nums = re.findall(r'\b\d+\b', text)
         amounts = [float(n) for n in all_nums if len(n) <=4]
         if amounts:
            amount = amount[-1]
            operator ="jio"
            if "airtel" in text: operator = "Airtel"
            elif "vi" in text:operator = "VI"
            elif "bsnl" in text: operator = "BSNL"
            if wallet.balance < amount:
                return Response({"reply": "Echarge ke liye wallet mein paise kam hai", "action":"open_add_money"})
            session['pending_tx']={
                'tx_type':'utility',
                'service_type':'Mobile',
                'operator': operator,
                'number': phone_no,
                'amount': amount,
                'order_label': f'AI Recharge({operator}) - {phone_no}'
            }
            session.modified = True
    
            return Response({
      
                "reply": f"Haan bhai,aapke number {phone_no} par {operator} ka Rs{amount} ka recharge set kar diya hai.", "action": "prepare_utility",
                "prefill": {"service_type": "Mobile", "operator": operator,"number": phone_no, "amount":amount}
      
            })
      if any(w in text for w in ['gas','cylinder','silender','indane','bharat gas','hp gas','lpg'])  :
          if any(w in text for w in ['book','bhar','bhr','pay','kar','kr','chaiye']):
           amt_match = re.search(r'\b(\d{3,4})\b',text)
           amount = float(amt_match.group(1)) if amt_match else 850.0
    
           operator = "Indane gas"
           if "bhrat"in text:
               operator = "Bharat Gas"
           elif "hp" in text :
               operator= "HP Gas"
           if wallet.balance < amount:
              return Response({
              "reply": f" Arre bhai,{operator} cylinder book karne ke liye wallet mein Rs{amount} nahi hain",
              "action":"open_add_money"
              }) 
           session['pending_tx']={
             'tx_type': 'utility',
             'service_type': 'Gas',
             'operator': operator,
             'number': 'LPG-BOOKING',
             'amount': amount,
             'order_label': f'AI Gas Booking({operator})'
           }
           session.modified = True
          return Response({
              "reply": f" haan bhai, {operator} cylinder(Rs{amount}) booking ke liye set kar diye hain pin briye    aap.",
              "action": "prepare_utility",
              "prefill":{"service_type": "Gas", "operator": operator, "number":"LPG-BOOKING","amount":amount}
          })
      if any(phrase in text for phrase in ['ho gya','kardiya','status kya hai', 'hua ki nahi', 'wo kar diya','kia  ki nahi']):
         last_payment = Payment.objects.filter(user=request.user).order_by('-created_at').first()
         if not last_payment:
          return Response({"reply": "Bhai abhi to koi kaam kiya hi nahi maine,pahle bolo to sahi kya krna hai", "action": "none"})
  
         order_info = last_payment.order_id.lower()
         amount = last_payment.amount
         if 'recharge' in order_info:
          return Response({"reply": f" Haan bhai wo recharge kar diya hai","action":"scroll_history"})
         elif 'gas' in order_info:
          return Response({"reply": f"haan bhai,wo gas book kar diya hain","action":"scroll_history"})
         elif 'bill' in order_info or 'uppcl' in order_info or 'electricity' in order_info:
          return Response({"reply": f"haan bhai wo bill bhar diya hai","action":"scroll_history"})
         elif 'transfer' in order_info:
          return Response({"reply": f"haan bhai,wo paise  bhaj diye ","action":"scroll_history"})
         else:
          return Response({"reply": f"haan bhai, wo kaam kar diya hai","action": "scroll_history"})
      if any(w in text for w in ['balance','paisa kitna hai','kitna bacha hai','wallet mein kitne']):
          return Response({"reply":f"Aapke wallet mein abhi total Rs{round(wallet.balance,2)} bache hain  bhai.","action":"none"})
      if any(w in text for w in ['history', 'transaction','pichhla','lena dena']):
         return Response({"reply":"yeh lo bhai,aapki transactions", "action": "scroll_history"})
      if any(w in text for w in ['add money', 'paisa add', 'wallet mein daalo','paisa jodo']):
          return Response({
              "reply": "Yeh lo bhai, Add Money section khol diya hai.",
              "action": "open_add_money"
          })
      if any(w in text for w in ['transfer', 'paise bhejo', ' send money'] ):
          return Response({"reply": "ye lo,UPI Transfer section par aa gye hain.","action":"open_transfer"})
      if any(w in text for w in ['recharge','bill','bijli','dth','gas']):
         return Response({"reply":"ye lo,Recharge aur bills ka section saamne hai","action":"open_recharge"})
      if any (word in text for word in ['jaldi','fast','turant','jaldi karo']):
         return Response({"reply":"haan bhai bas ek second do, abhi kar deta hoon","action":"none"})
      if any (word in text for word in ['hello','hi','namaste','hey','ram ram','bhai']):
          return Response({
              "reply": "Ram Ram bhai! Batao aaj kya kare?",
              "action" : "none"
          })
      if any(word in text for word in ['thank', 'shukriya','thanks']):
        return Response({"reply":"Are koi baat nahi bhai","action": "none"})
      return Response({
          "reply ": "Main samajh gya,par thoda saaf boliye.",
          "action": "none"
      })
     
  