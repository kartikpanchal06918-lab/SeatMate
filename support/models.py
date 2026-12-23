from django.db import models
from django.conf import settings
class SupportTicket(models.Model):
 STATUS=[('OPEN','Open'),('IN_PROGRESS','In progress'),('RESOLVED','Resolved')]
 user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE); subject=models.CharField(max_length=160); message=models.TextField(); status=models.CharField(max_length=20,choices=STATUS,default='OPEN'); created_at=models.DateTimeField(auto_now_add=True)
 def __str__(self): return f'{self.subject} ({self.status})'
