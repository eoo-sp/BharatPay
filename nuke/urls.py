
from django.urls import path
from .views import InitiatePaymentView, VerifyPaymentView, PaymentHistoryView
from .views import InitiatePaymentView, VerifyPaymentView
from .views import PaymentHistoryView,TransferMoneyView, InitiatePaymentView, VerifyPaymentView, UtilityRechargeview , AIChatCommandView 
from . import views


urlpatterns = [
  
  path('initiate/', InitiatePaymentView.as_view(), name='initiate-payment'),
  path('verify/', VerifyPaymentView.as_view(), name='verify'),
  path('history/', PaymentHistoryView.as_view(), name='payment-history'),
  path('transfer/', TransferMoneyView.as_view()),
  path('api/nuke/history/',PaymentHistoryView.as_view()),
  path('api/nuke/initiate/', InitiatePaymentView.as_view()),
  path('api/nuke/recharge', UtilityRechargeview .as_view ()),
  path('api/nuke/ai-chat' , AIChatCommandView.as_view()),
  path('api/nuke/initiate' ,InitiatePaymentView.as_view()),
  path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
  
]