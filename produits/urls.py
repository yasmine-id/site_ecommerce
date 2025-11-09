# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),  # page d’accueil
    path('home_design/', views.home_design, name="home_design"),
    path('shop/', views.shop, name='shop'),
    path('cart/', views.cart, name="cart"),
    path('checkout/', views.checkout, name="checkout"),
    path('update_item/', views.updateItem, name="update_item"),
    path('process_order/', views.processOrder, name="process_order"),  # Cette ligne doit exister
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
]