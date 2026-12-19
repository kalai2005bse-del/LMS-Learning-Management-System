from django.contrib import admin
from django.contrib.auth.models import User
from django import forms
from django.core.exceptions import ValidationError
from django.contrib.admin import AdminSite
from django.db.models import Sum
from django.utils import timezone
from .models import Course,Enrollment,StaffAssignment, Notification,CourseMaterial,StaffProfile,StaffSkill,ContactMessage,CourseDay,DailyQuestion,CourseCompletionRequest,CourseCertificate,StudentProfile,Payment,InternshipApplication,Internship,InternshipBatch,InternshipLearningMaterial,InternshipProject,InternshipCompletionRequest,InternshipCertificate
class CustomAdminSite(AdminSite):
    def index(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['total_students'] = User.objects.filter(
            is_staff=False,
            is_superuser=False
        ).count()
        extra_context['total_staff'] = User.objects.filter(
            is_staff=True,
            is_superuser=False
        ).count()
        extra_context['total_courses'] = Course.objects.count()
        extra_context['total_enrollments'] = Enrollment.objects.count()
        extra_context['total_enquiries'] = ContactMessage.objects.count()
        extra_context['unread_enquiries'] = ContactMessage.objects.filter(
            is_read=False
        ).count()
        extra_context['recent_enquiries'] = ContactMessage.objects.order_by(
            '-created_at'
        )[:5]
        extra_context['staff_confirmed_completions'] = (
            CourseCompletionRequest.objects.filter(
                status='STAFF_CONFIRMED'
            ).select_related(
                'enrollment__student',
                'enrollment__course',
                'reviewed_by'
            ).order_by('-reviewed_at')
        )

        
        extra_context['total_payments'] = Payment.objects.filter(
            payment_method='DEMO'
        ).count()

        successful_demo_payments = Payment.objects.filter(
            payment_method='DEMO',
            status='SUCCESS'
        )

        extra_context['successful_payments'] = (
            successful_demo_payments.count()
        )

        extra_context['total_demo_amount'] = (
            successful_demo_payments.aggregate(
                total=Sum('amount')
            )['total'] or 0
        )
        return super().index(request, extra_context)
admin.site.__class__ = CustomAdminSite
admin.site.index_template = 'admin/custom_index.html'
admin.site.register(Course)
admin.site.register(Enrollment)
class StaffAssignmentForm(forms.ModelForm):
    class Meta:
        model = StaffAssignment
        fields = '__all__'
    def clean(self):
        cleaned_data = super().clean()
        staff = cleaned_data.get('staff')
        enrollment = cleaned_data.get('enrollment')
        if staff and enrollment:
            try:
                profile = staff.staff_profile
            except StaffProfile.DoesNotExist:
                raise ValidationError(
                    'Please create a Staff Profile before assigning students.'
                )
            assigned_count = StaffAssignment.objects.filter(
                staff=staff
            ).exclude(
                pk=self.instance.pk
            ).count()
            if assigned_count >= profile.maximum_students:
                raise ValidationError(
                    f'{staff.username} has reached the maximum '
                    f'limit of {profile.maximum_students} students.'
                )
            required_skill = enrollment.course.required_skill
            if required_skill and not profile.skills.filter(
                id=required_skill.id
            ).exists():
                raise ValidationError(
                    f'{staff.username} does not have the required '
                    f'{required_skill.skill_name} skill for this course.'
                )
        return cleaned_data
class StaffAssignmentAdmin(admin.ModelAdmin):
    form = StaffAssignmentForm
    list_display = (
        'staff',
        'enrollment',
        'assigned_at'
    )
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'staff':
            kwargs['queryset'] = User.objects.filter(
                is_staff=True,
                is_superuser=False
            )
        if db_field.name == 'enrollment':
            assigned_enrollments = StaffAssignment.objects.values_list(
                'enrollment_id',
                flat=True
            )
            kwargs['queryset'] = Enrollment.objects.exclude(
                id__in=assigned_enrollments
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )
admin.site.register(StaffAssignment, StaffAssignmentAdmin)
class StaffProfileForm(forms.ModelForm):
    class Meta:
        model = StaffProfile
        fields = '__all__'
    def clean(self):
        cleaned_data = super().clean()
        minimum = cleaned_data.get('minimum_students')
        maximum = cleaned_data.get('maximum_students')
        if minimum is not None and minimum < 5:
            raise ValidationError(
                'Minimum students must be at least 5.'
            )
        if maximum is not None and maximum > 20:
            raise ValidationError(
                'Maximum students cannot exceed 20.'
            )
        if minimum is not None and maximum is not None:
            if maximum < minimum:
                raise ValidationError(
                    'Maximum students must be greater than minimum students.'
                )
        return cleaned_data
@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = (
        'staff',
        'gender',
        'role',
        'minimum_students',
        'maximum_students',
    )
    list_filter = ('gender', 'role')
    search_fields = ('staff__username',)
admin.site.register(Notification)
@admin.register(CourseMaterial)
class CourseMaterialAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'course',
        'uploaded_by',
        'created_at'
    )
    list_filter = ('course', 'created_at')
    search_fields = ('title', 'course__course_name')
    fields = (
        'course',
        'title',
        'description',
        'pdf_file',
        'video_file',
        'video_url',
        'uploaded_by'
    )
admin.site.register(StaffSkill)
@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at')
    search_fields = ('name', 'email', 'subject')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    def change_view(self, request, object_id, form_url='', extra_context=None):
        if request.method == 'GET':
            contact_message = self.get_object(request, object_id)
            if contact_message and not contact_message.is_read:
                contact_message.is_read = True
                contact_message.save(update_fields=['is_read'])
        return super().change_view(
            request, object_id, form_url, extra_context
        )
class DailyQuestionInline(admin.TabularInline):
    model = DailyQuestion
    extra = 10
    fields = (
        'question',
        'question_type',
        'option_a',
        'option_b',
        'option_c',
        'option_d',
        'correct_option',
        'marks'
    )
@admin.register(CourseDay)
class CourseDayAdmin(admin.ModelAdmin):
    list_display = ('course', 'day_number', 'title')
    list_filter = ('course',)
    search_fields = ('title', 'course__course_name')
    inlines = [DailyQuestionInline]
    ordering = ('course', 'day_number')
@admin.register(CourseCertificate)
class CourseCertificateAdmin(admin.ModelAdmin):
    list_display = (
        'certificate_number',
        'completion',
        'training_start_date',
        'training_end_date',
        'signatory_name',
        'issued_at',
    )
    readonly_fields = (
        'certificate_number',
        'issued_at',
        'issued_by',
    )
    fields = (
        'completion',
        'training_start_date',
        'training_end_date',
        'signatory_name',
        'certificate_number',
        'issued_at',
        'issued_by',
    )
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related(
            'completion__enrollment__student',
            'completion__enrollment__course'
        )
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'completion':
            kwargs['queryset'] = CourseCompletionRequest.objects.filter(
                status='STAFF_CONFIRMED'
            ).select_related(
                'enrollment__student',
                'enrollment__course'
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )
    def save_model(self, request, obj, form, change):
        obj.issued_by = request.user
        super().save_model(request, obj, form, change)
@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('student','gender',)
    list_filter = ('gender',)
    search_fields = (
        'student__username',
        'student__first_name',
        'student__last_name',
        'student__email',
    )
@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'student',
        'course',
        'amount',
        'payment_method',
        'status',
        'created_at',
    )
    list_filter = (
        'status',
        'payment_method',
        'created_at',
    )
    search_fields = (
        'student__username',
        'course__course_name',
    )
    ordering = ('-created_at',)
    readonly_fields = (
        'student',
        'course',
        'amount',
        'payment_method',
        'status',
        'created_at',
    )


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'company_name',
        'assigned_staff',
        'duration',
        'application_deadline',
        'available_positions',
        'status',
        'created_at',
    )
    list_filter = (
        'status',
        'application_deadline',
        'created_at',
        'assigned_staff',
    )
    search_fields = (
        'title',
        'company_name',
        'required_skills',
        'assigned_staff__username',
    )
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'assigned_staff':
            kwargs['queryset'] = User.objects.filter(
                is_staff=True,
                is_superuser=False
            )
        if db_field.name == 'posted_by':
            kwargs['queryset'] = User.objects.filter(
                is_superuser=True
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )
    def save_model(self, request, obj, form, change):
        if not obj.posted_by:
            obj.posted_by = request.user
        super().save_model(request, obj, form, change)
@admin.register(InternshipApplication)
class InternshipApplicationAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'internship',
        'status',
        'applied_at',
        'view_resume',
    )
    list_filter = (
        'status',
        'applied_at',
    )
    search_fields = (
        'student__username',
        'student__email',
        'internship__title',
        'internship__company_name',
    )
    readonly_fields = (
        'student',
        'internship',
        'resume',
        'applied_at',
    )
    fields = (
        'student',
        'internship',
        'resume',
        'status',
        'applied_at',
    )
    ordering = ('-applied_at',)
    def view_resume(self, obj):
        if obj.resume:
            return obj.resume.url
        return 'No Resume'
    view_resume.short_description = 'Resume'

@admin.register(InternshipBatch)
class InternshipBatchAdmin(admin.ModelAdmin):
    list_display = (
        'internship',
        'batch_number',
        'assigned_staff',
        'start_date',
        'end_date',
        'created_at',
    )
    list_filter = (
        'internship',
        'batch_number',
        'assigned_staff',
    )
    search_fields = (
        'internship__title',
        'assigned_staff__username',
    )
    readonly_fields = ('created_at',)
    ordering = ('internship', 'batch_number')
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'assigned_staff':
            kwargs['queryset'] = User.objects.filter(
                is_staff=True,
                is_superuser=False
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )
@admin.register(InternshipLearningMaterial)
class InternshipLearningMaterialAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'batch',
        'uploaded_by',
        'uploaded_at',
    )

    list_filter = (
        'batch',
        'uploaded_at',
    )

    search_fields = (
        'title',
        'description',
        'uploaded_by__username',
    )

    readonly_fields = ('uploaded_at',)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'uploaded_by':
            kwargs['queryset'] = User.objects.filter(
                is_staff=True,
                is_superuser=False
            )

        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )
@admin.register(InternshipCompletionRequest)
class InternshipCompletionRequestAdmin(admin.ModelAdmin):

    list_display = (
        'student_name',
        'internship_name',
        'batch_number',
        'project_name',
        'project_marks',
        'requested_by',
        'status',
        'requested_at',
    )

    list_filter = (
        'status',
        'requested_at',
    )

    search_fields = (
        'submission__student__username',
        'submission__student__first_name',
        'submission__project__title',
        'submission__project__batch__internship__title',
        'requested_by__username',
    )

    readonly_fields = (
        'submission',
        'requested_by',
        'requested_at',
        'reviewed_by',
        'reviewed_at',
    )

    fields = (
        'submission',
        'requested_by',
        'requested_at',
        'status',
        'admin_feedback',
        'reviewed_by',
        'reviewed_at',
    )

    ordering = ('-requested_at',)

    def student_name(self, obj):
        return obj.submission.student.username
    student_name.short_description = 'Student'

    def internship_name(self, obj):
        return obj.submission.project.batch.internship.title
    internship_name.short_description = 'Internship'

    def batch_number(self, obj):
        return obj.submission.project.batch.batch_number
    batch_number.short_description = 'Batch'

    def project_name(self, obj):
        return obj.submission.project.title
    project_name.short_description = 'Project'

    def project_marks(self, obj):
        return obj.submission.marks
    project_marks.short_description = 'Marks'

    def save_model(self, request, obj, form, change):

        if obj.status in ['APPROVED', 'REJECTED']:
            obj.reviewed_by = request.user
            obj.reviewed_at = timezone.now()

        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'submission__student',
            'submission__project',
            'submission__project__batch',
            'submission__project__batch__internship',
            'requested_by',
            'reviewed_by',
        )
@admin.register(InternshipCertificate)
class InternshipCertificateAdmin(admin.ModelAdmin):
    list_display = (
        'certificate_number',
        'student_name',
        'internship_name',
        'issued_at',
        'issued_by',
    )
    search_fields = (
        'certificate_number',
        'completion_request__submission__student__username',
        'completion_request__submission__project__batch__internship__title',
    )
    readonly_fields = (
        'certificate_number',
        'issued_at',
        'issued_by',
    )
    fields = (
        'completion_request',
        'certificate_number',
        'issued_at',
        'issued_by',
    )

    def student_name(self, obj):
        return obj.completion_request.submission.student.username
    student_name.short_description = 'Student'

    def internship_name(self, obj):
        return (
            obj.completion_request.submission
            .project.batch.internship.title
        )
    internship_name.short_description = 'Internship'

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'completion_request':
            kwargs['queryset'] = InternshipCompletionRequest.objects.filter(
                status='APPROVED'
            ).select_related(
                'submission__student',
                'submission__project__batch__internship'
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )

    def save_model(self, request, obj, form, change):
        obj.issued_by = request.user
        super().save_model(request, obj, form, change)
        if not obj.certificate_number:
            year = timezone.now().year
            obj.certificate_number = (
                f"LMS-INT-{year}-{obj.pk:04d}"
            )
            obj.save(update_fields=['certificate_number'])

