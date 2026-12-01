from django.contrib import admin

from .models import AutomationJob, JobExecution, SocialSource

admin.site.register(AutomationJob)
admin.site.register(JobExecution)
admin.site.register(SocialSource)
