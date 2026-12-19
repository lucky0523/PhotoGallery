from django.urls import path

from . import views

app_name = 'console'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('visits/', views.visits, name='visits'),
    path('uploader/', views.uploader_page, name='uploader'),
    path('editor/', views.editor_page, name='editor'),
]