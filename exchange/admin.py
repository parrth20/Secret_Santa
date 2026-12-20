from django.contrib import admin

from .models import Exclusion, Group, Membership

# Assignment is NOT registered on purpose: nobody, not even an admin,
# should be able to browse who drew whom.
admin.site.register(Group)
admin.site.register(Membership)
admin.site.register(Exclusion)
