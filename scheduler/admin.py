from django.contrib import admin
from .models import *
for model in [Faculty,Department,UserProfile,Course,Instructor,Room,TimeSlot,AcademicTerm,Cohort,SharedStudentGroup,InstructorAvailability,CourseOffering,TimetableVersion,TimetableEntry,TimetableApproval,VenueException,AuditLog]: admin.site.register(model)
