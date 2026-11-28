"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from nuke.views import login_view, signup_view

from django.contrib.auth import views as auth_views
from django.urls import path
from nuke.views import (
    home,
    InitiatePaymentView,
    VerifyPaymentView,
    PaymentHistoryView,
    TransferMoneyView,
    UtilityRechargeview,
    AIChatCommandView
    
)

urlpatterns = [
    path('admin/', admin.site.urls),

    path('', home, name='home'),
    path('api/nuke/initiate/' , InitiatePaymentView.as_view()),
    path('api/nuke/verify/' , VerifyPaymentView.as_view()),
    path('api/nuke/history/' , PaymentHistoryView.as_view()),
    path('api/nuke/transfer/' , TransferMoneyView.as_view()),
    path('api/nuke/recharge/' , UtilityRechargeview.as_view()),
    path('api/nuke/ai-chat' , AIChatCommandView.as_view()),
    path('logout/' , auth_views.LogoutView.as_view(next_page='/'), name='logout'),
    path('login/',login_view, name='login'),
    path('signup/', signup_view , name='signup'),
    
]
