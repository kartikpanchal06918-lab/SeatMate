from django.shortcuts import render,redirect
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

def signup(request):
 form=UserCreationForm(request.POST or None)
 if request.method=='POST' and form.is_valid():
  user=form.save(); login(request,user); messages.success(request,'Account created successfully.'); return redirect('/')
 return render(request,'registration/signup.html',{'form':form})
