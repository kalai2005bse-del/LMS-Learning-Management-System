from django.db import models
from django.contrib.auth.models import User
import uuid
from decimal import Decimal
class Course(models.Model):
    COURSE_TYPE_CHOICES = [
        ('FREE', 'Free Course'),
        ('PAID', 'Paid Course'),
    ]
    course_name = models.CharField(max_length=100)
    description = models.TextField()
    duration = models.CharField(max_length=50)
    category = models.CharField(max_length=50, default='Programming')
    required_skill = models.ForeignKey('StaffSkill',on_delete=models.SET_NULL,null=True,blank=True,related_name='courses')
    course_type = models.CharField(max_length=10,choices=COURSE_TYPE_CHOICES,default='FREE')
    fee = models.DecimalField(max_digits=10,decimal_places=2, default=Decimal('0.00'))
    def __str__(self):
        return self.course_name
class Enrollment(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE,related_name='student_enrollments')
    course = models.ForeignKey(Course,on_delete=models.CASCADE,related_name='course_enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('student', 'course')
    def __str__(self):
        return self.student.username + " - " + self.course.course_name
class Notification(models.Model):
    user = models.ForeignKey(User,on_delete=models.CASCADE,related_name='notifications')
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.user.username + " - " + self.message
class StaffAssignment(models.Model):
    staff = models.ForeignKey( User, on_delete=models.CASCADE,related_name='staff_assignments')
    enrollment = models.OneToOneField( Enrollment, on_delete=models.CASCADE,related_name='staff_assignment')
    assigned_at = models.DateTimeField(auto_now_add=True)
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            Notification.objects.create(
                user=self.enrollment.student,
                message=(
                    f"{self.staff.username} has been assigned "
                    f"to your {self.enrollment.course.course_name} course."
                )
            )
            Notification.objects.create(
                user=self.staff,
                message=(
                    f"{self.enrollment.student.username} has been assigned "
                    f"to you for the "
                    f"{self.enrollment.course.course_name} course."
                )
            )
    def __str__(self):
        return self.staff.username + " - " + self.enrollment.student.username
class CourseMaterial(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='materials')
    title = models.CharField(max_length=150)
    description = models.TextField()
    pdf_file = models.FileField(upload_to='course_materials/pdfs/', blank=True, null=True)
    video_url = models.URLField(blank=True, null=True)
    video_file = models.FileField(
        upload_to='course_materials/videos/',
        blank=True,
        null=True
    )
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.course.course_name + " - " + self.title
class StaffSkill(models.Model):
    skill_name = models.CharField(max_length=100, unique=True)
    def __str__(self):
        return self.skill_name

class StaffProfile(models.Model):
    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other'),
        ('Prefer not to say', 'Prefer not to say'),
    ]

    ROLE_CHOICES = [
        ('Python Trainer', 'Python Trainer'),
        ('Java Trainer', 'Java Trainer'),
        ('Database Trainer', 'Database Trainer'),
        ('Web Development Trainer', 'Web Development Trainer'),
        ('Full Stack Trainer', 'Full Stack Trainer'),
        ('SAP Trainer', 'SAP Trainer'),
        ('Frontend Trainer', 'Frontend Trainer'),
        ('Other', 'Other'),
    ]

    staff = models.OneToOneField(User,on_delete=models.CASCADE,related_name='staff_profile')
    gender = models.CharField(max_length=30,choices=GENDER_CHOICES,blank=True)
    profile_picture = models.ImageField(upload_to='staff_profiles/',blank=True,null=True)
    role = models.CharField(max_length=100, choices=ROLE_CHOICES)
    skills = models.ManyToManyField(StaffSkill,blank=True,related_name='staff_members')
    minimum_students = models.PositiveIntegerField(default=5)
    maximum_students = models.PositiveIntegerField(default=20)
    def __str__(self):
        return self.staff.username + " - " + self.role

class MaterialProgress(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE,related_name='material_progress')
    material = models.ForeignKey(CourseMaterial,on_delete=models.CASCADE,related_name='student_progress')
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )
    watched_seconds = models.PositiveIntegerField(default=0)
    video_duration = models.FloatField(default=0)
    class Meta:
        unique_together = ('student', 'material')
    def __str__(self):
        return self.student.username + " - " + self.material.title
class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    def __str__(self):
        return self.name + " - " + self.subject
class CourseDay(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE,related_name='course_days')
    day_number = models.PositiveIntegerField()
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('course', 'day_number')
        ordering = ['day_number']
    def __str__(self):
        return f"{self.course.course_name} - Day {self.day_number}"

class DailyQuestion(models.Model):
    QUESTION_TYPES = [
        ('MCQ', 'Multiple Choice'),
        ('WRITTEN', 'Written Answer'),
    ]

    day = models.ForeignKey(CourseDay,on_delete=models.CASCADE, related_name='questions')
    question = models.TextField()
    question_type = models.CharField(max_length=10,choices=QUESTION_TYPES, default='MCQ')
    option_a = models.CharField(max_length=255, blank=True)
    option_b = models.CharField(max_length=255, blank=True)
    option_c = models.CharField(max_length=255, blank=True)
    option_d = models.CharField(max_length=255, blank=True)
    correct_option = models.CharField(
        max_length=1,
        choices=[
            ('A', 'Option A'),
            ('B', 'Option B'),
            ('C', 'Option C'),
            ('D', 'Option D'),
        ],
        blank=True
    )
    marks = models.PositiveIntegerField(default=1)
    def __str__(self):
        return f"Day {self.day.day_number} - {self.question[:40]}"

class DailyAnswer(models.Model):
    student = models.ForeignKey('auth.User',on_delete=models.CASCADE,related_name='daily_answers')
    question = models.ForeignKey(DailyQuestion,on_delete=models.CASCADE,related_name='student_answers')
    attempt_number = models.PositiveIntegerField(default=1)
    selected_option = models.CharField(max_length=1, blank=True)
    written_answer = models.TextField(blank=True)
    marks_obtained = models.PositiveIntegerField(default=0)
    is_correct = models.BooleanField(default=False)
    is_evaluated = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = (
            'student',
            'question',
            'attempt_number'
        )
        ordering = ['attempt_number', 'question_id']
    def __str__(self):
        return (
            f"{self.student.username} - "
            f"{self.question} - "
            f"Attempt {self.attempt_number}"
        )
class CourseCompletionRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('STAFF_CONFIRMED', 'Staff Confirmed'),
        ('REJECTED', 'Rejected'),
    ]
    enrollment = models.OneToOneField(Enrollment,on_delete=models.CASCADE,related_name='completion_request')
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default='PENDING')
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True,blank=True)
    reviewed_by = models.ForeignKey('auth.User',on_delete=models.SET_NULL,null=True,blank=True,related_name='reviewed_course_completions')
    def __str__(self):
        return f"{self.enrollment.student.username} - {self.enrollment.course.course_name} - {self.status}"

def generate_certificate_number():
    return "LMS-" + uuid.uuid4().hex[:10].upper()
class CourseCertificate(models.Model):
    completion = models.OneToOneField(CourseCompletionRequest,on_delete=models.CASCADE,related_name='certificate')
    certificate_number = models.CharField(max_length=30,unique=True,default=generate_certificate_number)
    training_start_date = models.DateField()
    training_end_date = models.DateField()
    signatory_name = models.CharField(max_length=150,default="LMS Admin")
    issued_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL,null=True,blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.certificate_number} - {self.completion.enrollment.student.username}"
class StudentProfile(models.Model):
    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other'),
        ('Prefer not to say', 'Prefer not to say'),
    ]
    student = models.OneToOneField(User,on_delete=models.CASCADE,related_name='student_profile')
    gender = models.CharField(max_length=30,choices=GENDER_CHOICES,blank=True)
    def __str__(self):
        return self.student.username

class Payment(models.Model):
    PAYMENT_STATUS = [
        ('PENDING', 'Pending'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
    ]
    PAYMENT_METHOD = [
        ('DEMO', 'Demo Payment'),
    ]
    student = models.ForeignKey(User,on_delete=models.CASCADE,related_name='payments')
    course = models.ForeignKey(Course,on_delete=models.CASCADE,related_name='payments')
    razorpay_order_id = models.CharField(max_length=100,unique=True,blank=True,null=True)
    razorpay_payment_id = models.CharField(max_length=100,blank=True,null=True)
    razorpay_signature = models.CharField(max_length=255,blank=True,null=True)
    payment_method = models.CharField(max_length=20,choices=PAYMENT_METHOD,default='DEMO')
    amount = models.DecimalField(max_digits=10,decimal_places=2)
    status = models.CharField(max_length=10,choices=PAYMENT_STATUS, default='PENDING')

    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"{self.student.username} - {self.course.course_name}"

class Internship(models.Model):
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('CLOSED', 'Closed'),
    ]
    title = models.CharField(max_length=150)
    company_name = models.CharField(max_length=150)
    description = models.TextField()
    required_skills = models.TextField()
    duration = models.CharField(max_length=100)
    eligibility = models.TextField()
    application_deadline = models.DateField()
    available_positions = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=10,choices=STATUS_CHOICES,default='OPEN')
    assigned_staff = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True,
        limit_choices_to={
            'is_staff': True,
            'is_superuser': False
        },
        related_name='assigned_internships'
    )
    posted_by = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,related_name='posted_internships')
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.title


class InternshipApplication(models.Model):
    APPLICATION_STATUS = [
        ('PENDING', 'Pending'),
        ('SHORTLISTED', 'Shortlisted'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
    ]
    internship = models.ForeignKey(Internship,on_delete=models.CASCADE,related_name='applications')
    student = models.ForeignKey(User,on_delete=models.CASCADE,related_name='internship_applications')
    batch = models.ForeignKey('InternshipBatch',on_delete=models.SET_NULL,null=True, blank=True,related_name='applications')
    resume = models.FileField(upload_to='internship_resumes/')
    status = models.CharField(max_length=15,choices=APPLICATION_STATUS,default='PENDING')
    applied_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('internship', 'student')

    def __str__(self):
        return self.student.username + " - " + self.internship.title
    
class InternshipBatch(models.Model):
    internship = models.ForeignKey(Internship,on_delete=models.CASCADE,related_name='batches')
    batch_number = models.PositiveIntegerField()
    assigned_staff = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={
            'is_staff': True,
            'is_superuser': False
        },
        related_name='internship_batches'
    )
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ('internship', 'batch_number')
        ordering = ['batch_number']
    def __str__(self):
        return (
            f"{self.internship.title} - "
            f"Week {self.batch_number}"
        )
class InternshipLearningMaterial(models.Model):
    batch = models.ForeignKey(InternshipBatch,on_delete=models.CASCADE,related_name='learning_materials')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    material_file = models.FileField(upload_to='internship_materials/',blank=True,null=True)
    video_url = models.URLField(blank=True)
    uploaded_by = models.ForeignKey('auth.User',on_delete=models.CASCADE, related_name='uploaded_internship_materials')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']
    def __str__(self):
        return f"{self.title} - Week {self.batch.batch_number}"

class InternshipProject(models.Model):
    batch = models.ForeignKey(InternshipBatch,on_delete=models.CASCADE,related_name='projects')
    title = models.CharField(max_length=200)
    description = models.TextField()
    requirements = models.TextField(blank=True)
    due_date = models.DateField()
    created_by = models.ForeignKey('auth.User', on_delete=models.CASCADE,related_name='created_internship_projects')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
    def __str__(self):
        return f"{self.title} - Week {self.batch.batch_number}"

class InternshipProjectSubmission(models.Model):
    STATUS_CHOICES = [
        ('SUBMITTED', 'Submitted'),
        ('REVIEWED', 'Reviewed'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    project = models.ForeignKey(InternshipProject,on_delete=models.CASCADE,related_name='submissions')
    student = models.ForeignKey('auth.User',on_delete=models.CASCADE,related_name='internship_project_submissions')
    project_file = models.FileField(upload_to='internship_project_submissions/',blank=True,null=True)
    github_url = models.URLField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    marks = models.PositiveIntegerField(null=True,blank=True)
    feedback = models.TextField(blank=True)
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default='SUBMITTED')
    class Meta:
        unique_together = ('project', 'student')
        ordering = ['-submitted_at']

    def __str__(self):
        return f"{self.student.username} - {self.project.title}"

class InternshipCompletionRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    submission = models.OneToOneField(
        InternshipProjectSubmission,
        on_delete=models.CASCADE,
        related_name='completion_request'
    )
    requested_by = models.ForeignKey('auth.User',on_delete=models.CASCADE,related_name='sent_internship_completion_requests')
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default='PENDING')
    admin_feedback = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey('auth.User',on_delete=models.SET_NULL,null=True,blank=True,related_name='reviewed_internship_completion_requests')
    class Meta:
        ordering = ['-requested_at']

    def __str__(self):
        return f"{self.submission.student.username} - {self.status}"

class InternshipCertificate(models.Model):
    completion_request = models.OneToOneField(InternshipCompletionRequest,on_delete=models.CASCADE,related_name='certificate')
    certificate_number = models.CharField(max_length=50,unique=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issued_internship_certificates'
    )
    def __str__(self):
        return f"{self.certificate_number} - {self.completion_request.submission.student.username}"
