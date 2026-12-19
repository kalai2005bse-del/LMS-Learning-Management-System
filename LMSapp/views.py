from django.shortcuts import render, get_object_or_404, redirect
from .models import Course,Enrollment,Notification,StaffAssignment,CourseMaterial,StaffProfile,MaterialProgress,ContactMessage,CourseDay,DailyQuestion,DailyAnswer,CourseCompletionRequest,CourseCertificate,StudentProfile,Payment,Internship,InternshipApplication,InternshipBatch,InternshipLearningMaterial,InternshipProject,InternshipProjectSubmission,InternshipCompletionRequest,InternshipCertificate
from django.contrib.auth.forms import UserCreationForm,PasswordChangeForm
from django.contrib.auth import authenticate, login as auth_login, logout
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .forms import CourseMaterialForm
from django.views.decorators.http import require_POST
import razorpay
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from decimal import Decimal
from django.db import transaction
def home(request):
    course_data = Course.objects.all()
    return render(request, 'LMSapp/home.html', {'courses': course_data})
def about(request):
    return render(request,'LMSapp/about.html')
def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        ContactMessage.objects.create(
            name=name,
            email=email,
            subject=subject,
            message=message
        )
        messages.success(request,'Your message has been sent successfully!')
        return redirect('contact')
    return render(request, 'LMSapp/contact.html')
def courses(request):
    search = request.GET.get('search')
    category = request.GET.get('category')
    course_data = Course.objects.all()
    if search:
        course_data = course_data.filter(
            course_name__icontains=search
        )
    if category:
        course_data = course_data.filter(category=category)
    return render(request, 'LMSapp/courses.html', {'courses': course_data})
def course_details(request, id):
    course = get_object_or_404(Course, id=id)
    is_enrolled = False
    if request.user.is_authenticated:
        is_enrolled = Enrollment.objects.filter(
            student=request.user,
            course=course
        ).exists()
    return render(request, 'LMSapp/course_details.html', {
        'course': course,
        'is_enrolled': is_enrolled
    })
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.first_name = request.POST.get('first_name')
            user.last_name = request.POST.get('last_name')
            user.email = request.POST.get('email')
            user.save()
            gender = request.POST.get('gender', '')
            StudentProfile.objects.create(student=user,gender=gender)
            messages.success(request,'Registration successful! You can now login.')
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'LMSapp/register.html', {
        'form': form
    })
def student_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(
            request,
            username=username,
            password=password
        )
        if user is not None:
            auth_login(request, user)
            return redirect('home')
        else:
            return render(request, 'LMSapp/login.html', {
                'error': 'Invalid username or password'
            })
    return render(request, 'LMSapp/login.html')
def student_logout(request):
    logout(request)
    return redirect('login')

@login_required(login_url='login')
def dashboard(request):
    if request.user.is_staff and not request.user.is_superuser:
        return redirect('staff_dashboard')
    course_count = Enrollment.objects.filter(
        student=request.user
    ).count()
    total_courses = Course.objects.count()
    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')
    unread_count = notifications.filter(
        is_read=False
    ).count()
    return render(request, 'LMSapp/dashboard.html', {
        'course_count': course_count,
        'total_courses': total_courses,
        'notifications': notifications,
        'unread_count': unread_count
    })
@login_required(login_url='login')
@login_required(login_url='login')
def myprofile(request):
    try:
        student_profile = request.user.student_profile
    except StudentProfile.DoesNotExist:
        student_profile = None
    # Staff profile
    staff_profile = None
    if request.user.is_staff and not request.user.is_superuser:
        staff_profile = StaffProfile.objects.filter(
            staff=request.user
        ).first()
        if request.method == 'POST':
            if staff_profile and request.FILES.get('profile_picture'):
                staff_profile.profile_picture = request.FILES['profile_picture']
                staff_profile.save()
                messages.success(request,'Profile picture updated successfully!')
                return redirect('myprofile')
            else:
                messages.error(request,'Please select a profile picture.')
                return redirect('myprofile')
    # Student cannot upload profile picture
    elif request.method == 'POST':
        messages.error(request,'Students are not allowed to upload profile pictures.')
        return redirect('myprofile')
    return render(request,'LMSapp/profile.html',
        {
            'student_profile': student_profile,
            'staff_profile': staff_profile,
        }
    )
@login_required(login_url='login')
def edit_profile(request):
    student_profile, created = StudentProfile.objects.get_or_create(student=request.user)
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.save()
        gender = request.POST.get('gender', '')
        valid_genders = [
            choice[0]
            for choice in StudentProfile.GENDER_CHOICES
        ]
        if gender in valid_genders:
            student_profile.gender = gender
            student_profile.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('profile')
    return render(request, 'LMSapp/edit_profile.html', {
        'student_profile': student_profile
    })
def change_password(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if request.method=='POST':
        form=PasswordChangeForm(request.user,request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form=PasswordChangeForm(request.user)
    return render(request,'LMSapp/change_password.html',{'form':form})
@login_required(login_url='login')
@require_POST
def enroll_course(request, id):
    course = get_object_or_404(Course, id=id)
    # Block direct enrollment for paid courses
    if course.course_type == 'PAID':
        messages.warning(request,'This is a paid course. Please complete payment first.')
        return redirect('course_details', id=id)
    # Allow free course enrollment
    enrollment, created = Enrollment.objects.get_or_create(
        student=request.user,
        course=course
    )
    if created:
        messages.success(request,'Free course enrolled successfully!')
    else:
        messages.info(request,'You are already enrolled in this course.')
    return redirect('course_details', id=id)
@login_required(login_url='login')
def my_courses(request):
    enrollments = Enrollment.objects.filter(
        student=request.user
    ).select_related(
        'course',
        'staff_assignment__staff',
        'staff_assignment__staff__staff_profile'
    )
    return render( request,'LMSapp/my_courses.html',{'enrollments': enrollments})
@login_required(login_url='login')
def unenroll_course(request,id):
    if request.method=='POST':
        enrollment=Enrollment.objects.filter(
             student=request.user,   
             course_id=id  
        )
        if enrollment.exists():
            enrollment.delete()
            messages.success(request,"Course removed Successfull !....")
        else:
            messages.error(request,"You are not enrolled in this course")
    return redirect('my_courses')
@login_required(login_url='login')
def mark_notification_read(request, id):
    if request.method=='POST':
        notification=get_object_or_404(
            Notification,
            id=id,
            user=request.user
            )
        notification.is_read=True
        notification.save(update_fields=['is_read'])
    return redirect('dashboard')
@login_required(login_url='login')
def staff_dashboard(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    assignments = StaffAssignment.objects.filter(
        staff=request.user
    ).select_related(
        'enrollment__student',
        'enrollment__course'
    )
    assigned_count = assignments.count()
    staff_profile = None
    try:
        staff_profile = request.user.staff_profile
        minimum_students = staff_profile.minimum_students
        maximum_students = staff_profile.maximum_students

        if assigned_count < minimum_students:
            capacity_status = 'Below Minimum'
        elif assigned_count >= maximum_students:
            capacity_status = 'Full Capacity'
        else:
            capacity_status = 'Active'

        if maximum_students > 0:
            capacity_percentage = min(
                (assigned_count / maximum_students) * 100,
                100
            )
        else:
            capacity_percentage = 0
    except StaffProfile.DoesNotExist:
        minimum_students = 5
        maximum_students = 20
        capacity_status = 'Profile Not Set'
        capacity_percentage = 0
    staff_skills = (
        staff_profile.skills.all()
        if staff_profile else []
    )
    staff_gender = (
        staff_profile.gender
        if staff_profile else ''
    )
    if staff_profile and staff_profile.profile_picture:
        staff_image = staff_profile.profile_picture.url
    elif staff_gender == 'Female':
        staff_image = 'LMSapp/images/female_staff.png'
    elif staff_gender == 'Male':
        staff_image = 'LMSapp/images/male_staff.png'
    else:
        staff_image = 'LMSapp/images/LMS.webp'
    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')

    unread_count = notifications.filter(
        is_read=False
    ).count()

    my_materials = CourseMaterial.objects.filter(
        uploaded_by=request.user
    ).select_related(
        'course'
    ).order_by('-created_at')

    # Daily assessment attempt calculation
    def get_day_attempt(student, day):

        questions = list(day.questions.all())

        answers = list(
            DailyAnswer.objects.filter(
                student=student,
                question__day=day
            ).select_related(
                'question'
            ).order_by(
                'attempt_number',
                'question_id'
            )
        )

        attempts = {}

        for answer in answers:
            attempts.setdefault(
                answer.attempt_number,
                []
            ).append(answer)

        maximum_marks = sum(
            question.marks for question in questions
        )
        attempt_results = []
        for attempt_number, attempt_answers in attempts.items():
            earned_marks = sum(
                answer.marks_obtained
                for answer in attempt_answers
            )
            pending_count = sum(
                1 for answer in attempt_answers
                if not answer.is_evaluated
            )
            answered_count = len(attempt_answers)
            percentage = 0
            if maximum_marks > 0:
                percentage = round(
                    (earned_marks / maximum_marks) * 100,
                    2
                )
            is_fully_evaluated = (
                len(questions) == 10
                and answered_count == 10
                and pending_count == 0
            )
            attempt_results.append({
                'attempt_number': attempt_number,
                'earned_marks': earned_marks,
                'maximum_marks': maximum_marks,
                'answered_count': answered_count,
                'pending_count': pending_count,
                'percentage': percentage,
                'is_fully_evaluated': is_fully_evaluated,
            })
        latest_attempt = (
            max(
                attempt_results,
                key=lambda item: item['attempt_number']
            )
            if attempt_results else None
        )
        completed_attempts = [
            attempt for attempt in attempt_results
            if attempt['is_fully_evaluated']
        ]

        best_attempt = (
            max(
                completed_attempts,
                key=lambda item: (
                    item['percentage'],
                    item['attempt_number']
                )
            )
            if completed_attempts else None
        )
        selected_attempt = best_attempt or latest_attempt
        return {
            'selected_attempt': selected_attempt,
            'best_attempt': best_attempt,
            'total_questions': len(questions),
        }
    for assignment in assignments:
        video_progress = MaterialProgress.objects.filter(
            student=assignment.enrollment.student,
            material__course=assignment.enrollment.course
        ).exclude(
            material__video_file=''
        ).select_related(
            'material'
        )
        for progress in video_progress:
            progress.watched_minutes = round(
                progress.watched_seconds / 60,
                1
            )
            if progress.video_duration > 0:
                progress.watch_percentage = int(
                    (
                        progress.watched_seconds /
                        progress.video_duration
                    ) * 100
                )

                progress.watch_percentage = min(
                    progress.watch_percentage,
                    100
                )
            else:
                progress.watch_percentage = 0

        assignment.video_progress = video_progress

    # Student assessment total marks
    for assignment in assignments:
        student = assignment.enrollment.student
        course = assignment.enrollment.course
        days = CourseDay.objects.filter(
            course=course
        ).prefetch_related(
            'questions'
        ).order_by('day_number')
        total_marks = 0
        maximum_marks = 0
        pending_count = 0
        submitted_days = 0
        for day in days:
            result = get_day_attempt(student, day)
            selected_attempt = result['selected_attempt']
            if selected_attempt:
                total_marks += selected_attempt['earned_marks']
                maximum_marks += selected_attempt['maximum_marks']
                pending_count += selected_attempt['pending_count']
                if selected_attempt['answered_count'] == 10:
                    submitted_days += 1
        percentage = 0
        if maximum_marks > 0:
            percentage = round(
                (total_marks / maximum_marks) * 100,
                2
            )
        assignment.assessment_total_marks = total_marks
        assignment.assessment_maximum_marks = maximum_marks
        assignment.assessment_percentage = percentage
        assignment.assessment_pending_count = pending_count
        assignment.assessment_days = submitted_days
    # Day-wise assessment performance
    for assignment in assignments:
        student = assignment.enrollment.student
        days = CourseDay.objects.filter(
            course=assignment.enrollment.course
        ).prefetch_related(
            'questions'
        ).order_by('day_number')
        day_performance = []
        for day in days:
            result = get_day_attempt(student, day)
            selected_attempt = result['selected_attempt']
            best_attempt = result['best_attempt']
            if selected_attempt:
                answered_count = selected_attempt['answered_count']
                earned_marks = selected_attempt['earned_marks']
                maximum_marks = selected_attempt['maximum_marks']
                pending_count = selected_attempt['pending_count']
                day_percentage = selected_attempt['percentage']
                attempt_number = selected_attempt['attempt_number']
            else:
                answered_count = 0
                earned_marks = 0
                maximum_marks = sum(
                    question.marks
                    for question in day.questions.all()
                )
                pending_count = 0
                day_percentage = 0
                attempt_number = None
            is_completed = (
                best_attempt is not None
                and best_attempt['percentage'] >= 95
            )
            day_performance.append({
                'day_number': day.day_number,
                'title': day.title,
                'total_questions': result['total_questions'],
                'answered_count': answered_count,
                'earned_marks': earned_marks,
                'maximum_marks': maximum_marks,
                'percentage': day_percentage,
                'pending_count': pending_count,
                'attempt_number': attempt_number,
                'is_completed': is_completed,
            })
        assignment.day_performance = day_performance
    for assignment in assignments:
        student = assignment.enrollment.student
        course = assignment.enrollment.course
        video_materials = CourseMaterial.objects.filter(
            course=course,
            video_file__isnull=False
        ).exclude(
            video_file=''
        )

        total_videos = video_materials.count()
        completed_videos = 0
        total_video_duration = 0
        total_watched_seconds = 0

        for material in video_materials:

            progress = MaterialProgress.objects.filter(
                student=student,
                material=material
            ).first()

            if progress and progress.video_duration > 0:

                duration = progress.video_duration

                watched_seconds = min(
                    progress.watched_seconds,
                    duration
                )

                total_video_duration += duration
                total_watched_seconds += watched_seconds

                individual_video_percentage = (
                    watched_seconds / duration
                ) * 100

                if individual_video_percentage >= 95:
                    completed_videos += 1

        video_percentage = 0

        if total_video_duration > 0:
            video_percentage = round(
                (
                    total_watched_seconds /
                    total_video_duration
                ) * 100,
                2
            )

        videos_completed = (
            total_videos > 0
            and completed_videos == total_videos
            and video_percentage >= 95
        )

        course_days_list = CourseDay.objects.filter(
            course=course
        ).prefetch_related(
            'questions'
        ).order_by('day_number')

        total_days = course_days_list.count()
        completed_days = 0

        for day in course_days_list:

            result = get_day_attempt(student, day)
            best_attempt = result['best_attempt']

            if (
                best_attempt is not None
                and best_attempt['percentage'] >= 95
            ):
                completed_days += 1

        assessments_completed = (
            total_days > 0
            and completed_days == total_days
        )

        assignment.video_completion_percentage = video_percentage
        assignment.completed_videos = completed_videos
        assignment.total_videos = total_videos
        assignment.completed_assessment_days = completed_days
        assignment.total_assessment_days = total_days
        assignment.videos_completed = videos_completed
        assignment.assessments_completed = assessments_completed

        assignment.completion_eligible = (
            videos_completed and assessments_completed
        )
    eligible_completion_assignments = [
        assignment
        for assignment in assignments
        if assignment.completion_eligible
    ]
    assigned_course_ids = StaffAssignment.objects.filter(
        staff=request.user
    ).values_list(
        'enrollment__course_id',
        flat=True
    ).distinct()

    assigned_courses = Course.objects.filter(
        id__in=assigned_course_ids
    )
    course_days = CourseDay.objects.filter(
        course__in=assigned_courses
    ).select_related(
        'course'
    ).prefetch_related(
        'questions'
    )
    return render(request,'LMSapp/staff_dashboard.html',
        {
            'assignments': assignments,
            'notifications': notifications,
            'unread_count': unread_count,
            'my_materials': my_materials,
            'assigned_count': assigned_count,
            'minimum_students': minimum_students,
            'maximum_students': maximum_students,
            'capacity_status': capacity_status,
            'capacity_percentage': capacity_percentage,
            'staff_role': (
                staff_profile.role
                if staff_profile else 'Not Assigned'
            ),
            'staff_skills': staff_skills,
            'staff_profile': staff_profile,
            'staff_gender': staff_gender,
            'staff_image': staff_image,
            'assigned_courses': assigned_courses,
            'course_days': course_days,
            'eligible_completion_assignments': eligible_completion_assignments,
        }
    )
@login_required(login_url='login')
def create_course_day(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    assigned_course_ids = StaffAssignment.objects.filter(
        staff=request.user
    ).values_list(
        'enrollment__course_id',
        flat=True
    ).distinct()
    assigned_courses = Course.objects.filter(
        id__in=assigned_course_ids
    )
    if request.method == 'POST':
        course_id = request.POST.get('course')
        day_number = request.POST.get('day_number')
        title = request.POST.get('title')
        description = request.POST.get('description')
        course = assigned_courses.filter(
            id=course_id
        ).first()
        if not course:
            messages.error(request, 'Invalid course selection.')
            return redirect('create_course_day')
        try:
            day_number = int(day_number)
            if day_number <= 0:
                raise ValueError
        except (ValueError, TypeError):
            messages.error(request, 'Enter a valid day number.')
            return redirect('create_course_day')
        if CourseDay.objects.filter(
            course=course,
            day_number=day_number
        ).exists():
            messages.error(request, 'This day already exists.')
            return redirect('create_course_day')
        CourseDay.objects.create(
            course=course,
            day_number=day_number,
            title=title,
            description=description
        )
        messages.success(request, 'Course day created successfully!')
        return redirect('staff_dashboard')
    return render(request, 'LMSapp/create_course_day.html', {
        'assigned_courses': assigned_courses
    })
@login_required(login_url='login')
def course_materials(request, id):
    enrollment = get_object_or_404(
        Enrollment,
        student=request.user,
        course_id=id
    )
    materials = CourseMaterial.objects.filter(
        course=enrollment.course,
        uploaded_by__is_staff=True,
        uploaded_by__is_superuser=False
    ).order_by('-created_at')
    completed_materials = MaterialProgress.objects.filter(
        student=request.user,
        material__in=materials,
        is_completed=True
    ).values_list('material_id', flat=True)
    total_materials = materials.count()
    completed_count = MaterialProgress.objects.filter(
        student=request.user,
        material__in=materials,
        is_completed=True
    ).count()
    progress_percentage = 0
    if total_materials > 0:
        progress_percentage = round(
            (completed_count / total_materials) * 100
        )
    return render(request, 'LMSapp/course_materials.html', {
        'course': enrollment.course,
        'materials': materials,
        'completed_materials': completed_materials,
        'total_materials': total_materials,
        'completed_count': completed_count,
        'progress_percentage': progress_percentage
    })
@login_required(login_url='login')
def upload_course_material(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    assigned_course_ids = StaffAssignment.objects.filter(
        staff=request.user
    ).values_list(
        'enrollment__course_id',
        flat=True
    ).distinct()
    assigned_courses = Course.objects.filter(
        id__in=assigned_course_ids
    )
    if request.method == 'POST':
        form = CourseMaterialForm(request.POST, request.FILES)
        form.fields['course'].queryset = assigned_courses
        if form.is_valid():
            material = form.save(commit=False)
            material.uploaded_by = request.user
            if not material.pdf_file and not material.video_file and not material.video_url:
                messages.error(request,'Please upload a PDF, MP4 video or enter a video URL.')
            else:
                material.save()
                messages.success(request,'Course material uploaded successfully!')
                return redirect('staff_dashboard')
        else:
            messages.error(request,'Please check the form. Some details are invalid.')
    else:
        form = CourseMaterialForm()
    form.fields['course'].queryset = assigned_courses
    return render(request,'LMSapp/upload_course_material.html',{
         'form': form,
            'assigned_courses': assigned_courses
        })
@login_required(login_url='login')
def edit_course_material(request, id):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    material = get_object_or_404(
        CourseMaterial,
        id=id,
        uploaded_by=request.user
    )
    if request.method == 'POST':
        material.title = request.POST.get('title')
        material.description = request.POST.get('description')
        material.video_url = request.POST.get('video_url')
        if request.FILES.get('pdf_file'):
            material.pdf_file = request.FILES.get('pdf_file')
        if request.FILES.get('video_file'):
            material.video_file = request.FILES.get('video_file')
        material.save()
        messages.success(request, 'Material updated successfully!')
        return redirect('staff_dashboard')
    return render( request,'LMSapp/edit_course_material.html',{'material': material})
@login_required(login_url='login')
def delete_course_material(request, id):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    material = get_object_or_404(
        CourseMaterial,
        id=id,
        uploaded_by=request.user
    )
    if request.method == 'POST':
        material.delete()
        messages.success(request, 'Material deleted successfully!')
    return redirect('staff_dashboard')

@login_required(login_url='login')
def mark_material_completed(request, material_id):
    if request.method == 'POST':
        material = get_object_or_404(
            CourseMaterial,
            id=material_id
        )
        enrollment = Enrollment.objects.filter(
            student=request.user,
            course=material.course
        ).exists()
        if not enrollment:
            messages.error(
                request,
                "You are not enrolled in this course."
            )
            return redirect('my_courses')
        progress, created = MaterialProgress.objects.get_or_create(
            student=request.user,
            material=material
        )
        if not progress.is_completed:
            progress.is_completed = True
            progress.completed_at = timezone.now()
            progress.save()
            messages.success(
                request,
                "Learning material completed successfully!"
            )
        else:
            messages.info(
                request,
                "This material is already completed."
            )
    return redirect(
        'course_materials',
        id=material.course.id
    )
@login_required(login_url='login')
def save_video_progress(request, material_id):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Invalid request'},
            status=405
        )
    material = get_object_or_404(CourseMaterial,id=material_id)
    enrollment = Enrollment.objects.filter(student=request.user,course=material.course).exists()
    if not enrollment:
        return JsonResponse(
            {'status': 'error', 'message': 'Not enrolled'},
            status=403
        )
    try:
        current_time = float(request.POST.get('current_time', 0))
        duration = float(request.POST.get('duration', 0))
    except (ValueError, TypeError):
        return JsonResponse({'status': 'error', 'message': 'Invalid video time'},
            status=400
        )
    if current_time < 0 or duration <= 0:
        return JsonResponse({'status': 'error', 'message': 'Invalid video duration'},
            status=400
        )
    progress, created = MaterialProgress.objects.get_or_create(
        student=request.user,
        material=material
    )
    progress.watched_seconds = max(
        progress.watched_seconds,
        min(int(current_time), int(duration))
    )
    progress.video_duration = max(progress.video_duration,duration)
    if progress.watched_seconds >= progress.video_duration * 0.9:
        progress.is_completed = True
        progress.completed_at = timezone.now()
    progress.save()
    percentage = round(
        (progress.watched_seconds / progress.video_duration) * 100
    )
    return JsonResponse({
        'status': 'success',
        'watched_seconds': progress.watched_seconds,
        'percentage': percentage,
        'completed': progress.is_completed
    })
@login_required(login_url='login')
def manage_daily_questions(request, day_id):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    assigned_course_ids = StaffAssignment.objects.filter(
        staff=request.user
    ).values_list(
        'enrollment__course_id',
        flat=True
    ).distinct()
    day = get_object_or_404(
        CourseDay,
        id=day_id,
        course_id__in=assigned_course_ids
    )
    questions = DailyQuestion.objects.filter(
        day=day
    ).order_by('id')
    if request.method == 'POST':
        if questions.count() >= 10:
            messages.error(
                request,
                'Already 10 questions created for this day.'
            )
            return redirect(
                'manage_daily_questions',
                day_id=day.id
            )
        question = request.POST.get('question', '').strip()
        question_type = request.POST.get('question_type')
        marks = request.POST.get('marks', 1)
        if not question:
            messages.error(request, 'Enter a question.')
            return redirect(
                'manage_daily_questions',
                day_id=day.id
            )
        if question_type not in ['MCQ', 'WRITTEN']:
            messages.error(request, 'Select a valid question type.')
            return redirect(
                'manage_daily_questions',
                day_id=day.id
            )
        try:
            marks = int(marks)
            if marks <= 0:
                raise ValueError
        except (ValueError, TypeError):
            messages.error(request, 'Enter valid marks.')
            return redirect(
                'manage_daily_questions',
                day_id=day.id
            )
        option_a = ''
        option_b = ''
        option_c = ''
        option_d = ''
        correct_option = ''
        if question_type == 'MCQ':
            option_a = request.POST.get('option_a', '').strip()
            option_b = request.POST.get('option_b', '').strip()
            option_c = request.POST.get('option_c', '').strip()
            option_d = request.POST.get('option_d', '').strip()
            correct_option = request.POST.get('correct_option', '')
            if not all([option_a, option_b, option_c, option_d]):
                messages.error(request, 'Fill all four options.')
                return redirect(
                    'manage_daily_questions',
                    day_id=day.id
                )
            if correct_option not in ['A', 'B', 'C', 'D']:
                messages.error(request, 'Select the correct option.')
                return redirect(
                    'manage_daily_questions',
                    day_id=day.id
                )
        DailyQuestion.objects.create(
            day=day,
            question=question,
            question_type=question_type,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            marks=marks
        )
        messages.success(request, 'Question added successfully!')
        return redirect(
            'manage_daily_questions',
            day_id=day.id
        )
    return render( request,'LMSapp/manage_daily_questions.html',
        {
            'day': day,
            'questions': questions,
            'question_count': questions.count(),
            'remaining_questions': 10 - questions.count()
        }
    )
@login_required(login_url='login')
def student_daily_assessment(request, day_id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('home')
    day = get_object_or_404(
        CourseDay,
        id=day_id
    )
    enrollment = Enrollment.objects.filter(student=request.user,course=day.course).first()
    if not enrollment:
        messages.error(request,'You are not enrolled in this course.')
        return redirect('courses')
    questions = DailyQuestion.objects.filter(day=day).order_by('id')
    if questions.count() != 10:
        messages.warning(request,'This assessment is not ready yet.')
        return redirect('dashboard')
    answers = DailyAnswer.objects.filter(student=request.user,question__day=day)
    return render(request,'LMSapp/student_daily_assessment.html',{
            'day': day,
            'questions': questions,
            'answers': answers,
        }
    )
@login_required(login_url='login')
def submit_daily_assessment(request, day_id):
    if request.method != 'POST':
        return redirect('dashboard')
    if request.user.is_staff or request.user.is_superuser:
        return redirect('home')
    day = get_object_or_404(CourseDay, id=day_id)
    enrollment = Enrollment.objects.filter(
        student=request.user,
        course=day.course
    ).first()
    if not enrollment:
        messages.error(request, 'You are not enrolled in this course.')
        return redirect('courses')
    questions = DailyQuestion.objects.filter(
        day=day
    ).order_by('id')
    if questions.count() != 10:
        messages.error(request, 'Assessment is not ready yet.')
        return redirect('dashboard')

    submitted_answers = []
    for question in questions:
        answer_key = f'question_{question.id}'
        student_answer = request.POST.get(answer_key, '').strip()
        if not student_answer:
            messages.error(request, 'Please answer all questions.')
            return redirect(
                'student_daily_assessment',
                day_id=day.id
            )

        if question.question_type == 'MCQ':
            if student_answer not in ['A', 'B', 'C', 'D']:
                messages.error(request, 'Invalid MCQ answer.')
                return redirect(
                    'student_daily_assessment',
                    day_id=day.id
                )
            is_correct = (student_answer == question.correct_option)
            marks = question.marks if is_correct else 0
            submitted_answers.append({
                'question': question,
                'selected_option': student_answer,
                'written_answer': '',
                'marks_obtained': marks,
                'is_correct': is_correct,
                'is_evaluated': True,
            })
        elif question.question_type == 'WRITTEN':
            submitted_answers.append({
                'question': question,
                'selected_option': '',
                'written_answer': student_answer,
                'marks_obtained': 0,
                'is_correct': False,
                'is_evaluated': False,
            })

        else:
            messages.error(request, 'Invalid question type.')
            return redirect('student_daily_assessment',day_id=day.id)
    previous_attempt = DailyAnswer.objects.filter(
        student=request.user,
        question__day=day
    ).order_by('-attempt_number').values_list(
        'attempt_number',
        flat=True
    ).first()

    attempt_number = (
        previous_attempt + 1
        if previous_attempt is not None
        else 1
    )
    for answer in submitted_answers:
        DailyAnswer.objects.create(
            student=request.user,
            attempt_number=attempt_number,
            **answer
        )
    messages.success(request,f'Assessment Attempt {attempt_number} submitted successfully!')
    return redirect('dashboard')
@login_required(login_url='login')
def my_daily_assessments(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('home')
    enrolled_course_ids = Enrollment.objects.filter(
        student=request.user
    ).values_list('course_id', flat=True)
    course_days = CourseDay.objects.filter(
        course_id__in=enrolled_course_ids
    ).select_related(
        'course'
    ).prefetch_related(
        'questions'
    ).order_by('course', 'day_number')

    course_results = {}

    for day in course_days:

        questions = list(day.questions.all())
        total_questions = len(questions)

        maximum_marks = sum(
            question.marks for question in questions
        )
        answers = list(
            DailyAnswer.objects.filter(
                student=request.user,
                question__day=day
            ).select_related(
                'question'
            ).order_by(
                'attempt_number', 'question_id'
            )
        )
        attempts = {}
        for answer in answers:
            attempts.setdefault(
                answer.attempt_number, []
            ).append(answer)
        attempt_results = []
        for attempt_number, attempt_answers in attempts.items():
            total_marks = sum(
                answer.marks_obtained
                for answer in attempt_answers
            )

            pending_count = sum(
                1 for answer in attempt_answers
                if not answer.is_evaluated
            )

            answered_count = len(attempt_answers)

            percentage = 0

            if maximum_marks > 0:
                percentage = round(
                    (total_marks / maximum_marks) * 100, 2
                )

            is_complete = (
                total_questions == 10
                and answered_count == 10
                and pending_count == 0
            )
            attempt_results.append({
                'attempt_number': attempt_number,
                'answers': attempt_answers,
                'total_marks': total_marks,
                'maximum_marks': maximum_marks,
                'pending_count': pending_count,
                'answered_count': answered_count,
                'percentage': percentage,
                'is_complete': is_complete,
            })

        latest_attempt = (
            max(
                attempt_results,
                key=lambda item: item['attempt_number']
            )
            if attempt_results else None
        )

        completed_attempts = [
            attempt for attempt in attempt_results
            if attempt['is_complete']
        ]

        best_attempt = (
            max(
                completed_attempts,
                key=lambda item: (
                    item['percentage'],
                    item['attempt_number']
                )
            )
            if completed_attempts else None
        )
        display_attempt = best_attempt or latest_attempt
        day.total_marks = (
            display_attempt['total_marks']
            if display_attempt else 0
        )

        day.maximum_marks = maximum_marks

        day.percentage = (
            display_attempt['percentage']
            if display_attempt else 0
        )

        day.pending_count = (
            latest_attempt['pending_count']
            if latest_attempt else 0
        )

        day.is_submitted = (
            latest_attempt is not None
            and latest_attempt['answered_count'] == 10
        )

        day.best_percentage = (
            best_attempt['percentage']
            if best_attempt else 0
        )

        day.is_completed = (
            best_attempt is not None
            and best_attempt['percentage'] >= 95
        )

        day.latest_attempt_number = (
            latest_attempt['attempt_number']
            if latest_attempt else 0
        )
        day.attempt_count = len(attempt_results)
        day.can_retake = (
            latest_attempt is not None
            and not day.is_completed
        )
        day.student_answers = (
            display_attempt['answers']
            if display_attempt else []
        )
        course_results.setdefault(
            day.course_id, []
        ).append({
            'total_marks': day.total_marks,
            'maximum_marks': maximum_marks,
            'pending_count': day.pending_count,
            'is_submitted': day.is_submitted,
        })
    enrolled_courses = Course.objects.filter(
        id__in=enrolled_course_ids
    )
    for course in enrolled_courses:
        results = course_results.get(course.id, [])
        course.total_marks = sum(
            item['total_marks'] for item in results
        )
        course.maximum_marks = sum(
            item['maximum_marks'] for item in results
        )
        course.pending_count = sum(
            item['pending_count'] for item in results
        )
        course.percentage = 0
        if course.maximum_marks > 0:
            course.percentage = round(
                (
                    course.total_marks /
                    course.maximum_marks
                ) * 100, 2
            )
        course.submitted_days = sum(
            1 for item in results
            if item['is_submitted']
        )
    return render(request,'LMSapp/my_daily_assessments.html',
        {
            'course_days': course_days,
            'enrolled_courses': enrolled_courses
        }
    )

@login_required(login_url='login')
def evaluate_daily_answers(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    assigned_course_ids = StaffAssignment.objects.filter(
        staff=request.user
    ).values_list(
        'enrollment__course_id',
        flat=True
    ).distinct()
    if request.method == 'POST':
        answer_id = request.POST.get('answer_id')
        marks = request.POST.get('marks', '')
        answer = get_object_or_404(
            DailyAnswer,
            id=answer_id,
            question__day__course_id__in=assigned_course_ids,
            question__question_type='WRITTEN',
            is_evaluated=False
        )
        try:
            marks = int(marks)
            if marks < 0 or marks > answer.question.marks:
                raise ValueError
        except (ValueError, TypeError):
            messages.error(request, 'Enter valid marks.')
            return redirect('evaluate_daily_answers')
        answer.marks_obtained = marks
        answer.is_correct = marks > 0
        answer.is_evaluated = True
        answer.save()
        messages.success(request,'Student answer evaluated successfully!')
        return redirect('evaluate_daily_answers')
    student_answers = DailyAnswer.objects.filter(
        question__day__course_id__in=assigned_course_ids
    ).select_related(
        'student',
        'question',
        'question__day',
        'question__day__course'
    ).order_by(
        'question__day__day_number',
        'student__username',
        'question__id'
    )
    return render(request,'LMSapp/evaluate_daily_answers.html',{'student_answers': student_answers})
@login_required(login_url='login')
def request_course_completion(request, enrollment_id):
    if request.user.is_staff:
        return redirect('dashboard')
    enrollment = get_object_or_404(
        Enrollment,
        id=enrollment_id,
        student=request.user
    )
    completion_request, created = CourseCompletionRequest.objects.get_or_create(
        enrollment=enrollment
    )
    if created:
        messages.success(request,'Course completion request sent successfully!')
    else:
        messages.info(request,'You have already submitted a completion request.')
    return redirect('my_courses')
@login_required(login_url='login')
@require_POST
def send_course_completion_to_admin(request, enrollment_id):
    if not request.user.is_staff or request.user.is_superuser:
        messages.error(request,"You are not allowed to perform this action.")
        return redirect('dashboard')
    assignment = get_object_or_404(
        StaffAssignment.objects.select_related(
            'enrollment__student',
            'enrollment__course'
        ),
        enrollment_id=enrollment_id,
        staff=request.user
    )
    enrollment = assignment.enrollment
    student = enrollment.student
    course = enrollment.course
    video_materials = CourseMaterial.objects.filter(
        course=course,
        video_file__isnull=False
    ).exclude(video_file='')

    total_videos = video_materials.count()
    completed_videos = 0
    total_duration = 0
    total_watched = 0
    all_videos_passed = True

    for material in video_materials:
        progress = MaterialProgress.objects.filter(
            student=student,
            material=material
        ).first()

        if not progress or progress.video_duration <= 0:
            all_videos_passed = False
            continue

        duration = progress.video_duration
        watched = min(progress.watched_seconds, duration)

        total_duration += duration
        total_watched += watched

        video_percentage = (watched / duration) * 100

        if video_percentage >= 95:
            completed_videos += 1
        else:
            all_videos_passed = False

    overall_video_percentage = (
        (total_watched / total_duration) * 100
        if total_duration > 0 else 0
    )
    videos_completed = (
        total_videos > 0
        and completed_videos == total_videos
        and all_videos_passed
        and overall_video_percentage >= 95
    )
    course_days = CourseDay.objects.filter(course=course)

    total_days = course_days.count()
    completed_days = 0
    for day in course_days:
        questions = list(day.questions.all())
        answers = DailyAnswer.objects.filter(
            student=student,
            question__day=day
        )
        question_count = len(questions)
        answer_count = answers.count()
        pending_count = answers.filter(
            is_evaluated=False
        ).count()
        maximum_marks = sum(
            question.marks for question in questions
        )
        earned_marks = sum(
            answer.marks_obtained for answer in answers
        )
        assessment_percentage = (
            (earned_marks / maximum_marks) * 100
            if maximum_marks > 0 else 0
        )
        if (
            question_count == 10
            and answer_count == 10
            and pending_count == 0
            and maximum_marks > 0
            and assessment_percentage >= 95
        ):
            completed_days += 1
    assessments_completed = (
        total_days > 0
        and completed_days == total_days
    )
    if not videos_completed or not assessments_completed:
        messages.error(request,
            "Student must complete at least 95% video progress "
            "and score at least 95% in every daily assessment. "
            "All 10 questions must be answered and written answers evaluated."
        )
        return redirect('staff_dashboard')
    completion, created = CourseCompletionRequest.objects.get_or_create(
        enrollment=enrollment
    )
    if completion.status == 'STAFF_CONFIRMED':
        messages.info(request,"This student's course completion has already been sent to Admin.")
        return redirect('staff_dashboard')
    completion.status = 'STAFF_CONFIRMED'
    completion.reviewed_by = request.user
    completion.reviewed_at = timezone.now()
    completion.save()
    messages.success(request,f"{student.username}'s {course.course_name} completion "
        "has been sent to Admin successfully."
    )
    return redirect('staff_dashboard')
@login_required(login_url='login')
def view_certificate(request, certificate_id):
    certificate = get_object_or_404(
        CourseCertificate.objects.select_related(
            'completion__enrollment__student',
            'completion__enrollment__course',
            'issued_by'
        ),
        id=certificate_id,
        completion__enrollment__student=request.user
    )
    return render(request,'LMSapp/certificate_view.html',
        {'certificate': certificate}
    )
@login_required(login_url='login')
def my_certificates(request):
    certificates = CourseCertificate.objects.filter(
        completion__enrollment__student=request.user
    ).select_related(
        'completion__enrollment__course'
    ).order_by('-issued_at')
    return render(request,'LMSapp/my_certificates.html',
        {'certificates': certificates}
    )
def get_razorpay_client():
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise ValueError("Razorpay credentials are not configured.")
    return razorpay.Client(
        auth=(
            settings.RAZORPAY_KEY_ID,
            settings.RAZORPAY_KEY_SECRET
        )
    )
@login_required(login_url='login')
@require_POST
def create_payment_order(request, id):
    if request.user.is_staff or request.user.is_superuser:
        messages.error(request, 'Only students can purchase courses.')
        return redirect('courses')
    course = get_object_or_404(Course, id=id)

    if course.course_type != 'PAID':
        messages.error(request, 'This is a free course.')
        return redirect('course_details', id=id)

    if Enrollment.objects.filter(
        student=request.user,
        course=course
    ).exists():
        messages.info(request, 'You are already enrolled.')
        return redirect('course_details', id=id)
    if course.fee <= 0:
        messages.error(request, 'Invalid course fee.')
        return redirect('course_details', id=id)
    return render(request, 'LMSapp/payment_checkout.html', {
        'course': course,
    })
@login_required(login_url='login')
@require_POST
def verify_payment(request):
    if request.user.is_staff or request.user.is_superuser:
        messages.error(request,'Only students can complete demo payments.')
        return redirect('courses')
    course_id = request.POST.get('course_id')
    course = get_object_or_404(Course,id=course_id,course_type='PAID')
    if course.fee <= 0:
        messages.error(request, 'Invalid course fee.')
        return redirect('course_details', id=course.id)
    with transaction.atomic():
        enrollment, created = Enrollment.objects.get_or_create(
            student=request.user,
            course=course
        )
        if created:
            Payment.objects.create(
                student=request.user,
                course=course,
                amount=course.fee,
                status='SUCCESS',
                payment_method='DEMO'
            )
            messages.success(request,'Demo Payment Successful! You are enrolled in the course.')
        else:
            messages.info(request,'You are already enrolled in this course.')
    return redirect('my_courses')
@login_required(login_url='login')
def student_payment_history(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    payments = Payment.objects.filter(
        student=request.user
    ).select_related(
        'course'
    ).order_by('-created_at')
    return render(request,'LMSapp/student_payment_history.html',
        {
            'payments': payments,
        }
    )
@login_required(login_url='login')
def payment_receipt(request, id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    payment = get_object_or_404(Payment,id=id,student=request.user,status='SUCCESS')
    return render(request,'LMSapp/payment_receipt.html',{'payment': payment})

@login_required(login_url='login')
def internship_list(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    today = timezone.localdate()
    internships = Internship.objects.filter(
        status='OPEN',
        application_deadline__gte=today
    ).order_by('-created_at')
    applied_internship_ids = InternshipApplication.objects.filter(
        student=request.user
    ).values_list('internship_id', flat=True)
    return render( request,'LMSapp/internship_list.html',
        {
            'internships': internships,
            'applied_internship_ids': applied_internship_ids,
        }
    )

@login_required(login_url='login')
def internship_detail(request, internship_id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    internship = get_object_or_404(
        Internship,
        id=internship_id
    )
    already_applied = InternshipApplication.objects.filter(
        internship=internship,
        student=request.user
    ).exists()
    return render(request,'LMSapp/internship_detail.html',
        {
            'internship': internship,
            'already_applied': already_applied,
        }
    )

@login_required(login_url='login')
@require_POST
def apply_internship(request, internship_id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    internship = get_object_or_404(
        Internship,
        id=internship_id
    )
    today = timezone.localdate()
    if internship.status != 'OPEN':
        messages.error(request, 'This internship is closed.')
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    if internship.application_deadline < today:
        messages.error(request, 'Application deadline has passed.')
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    if internship.available_positions <= 0:
        messages.error(request, 'No positions are currently available.')
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    if InternshipApplication.objects.filter(
        internship=internship,
        student=request.user
    ).exists():
        messages.warning(request, 'You have already applied.')
        return redirect('my_internship_applications')
    resume = request.FILES.get('resume')
    if not resume:
        messages.error(request, 'Please upload your resume.')
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    allowed_extensions = ['pdf', 'doc', 'docx']
    extension = (
        resume.name.rsplit('.', 1)[-1].lower()
        if '.' in resume.name else ''
    )
    if extension not in allowed_extensions:
        messages.error(
            request,
            'Upload your resume as PDF, DOC or DOCX.'
        )
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    if resume.size > 5 * 1024 * 1024:
        messages.error(
            request,
            'Resume file must be 5 MB or smaller.'
        )
        return redirect(
            'internship_detail',
            internship_id=internship.id
        )
    with transaction.atomic():
        batches = InternshipBatch.objects.filter(
            internship=internship
        ).order_by(
            'batch_number'
        ).select_for_update()

        selected_batch = None

        for batch in batches:
            student_count = batch.applications.count()
            if student_count < 5:
                selected_batch = batch
                break
        InternshipApplication.objects.create(
            internship=internship,
            student=request.user,
            resume=resume,
            batch=selected_batch
        )
    if selected_batch:
        messages.success(request,
            f'Application submitted successfully! '
            f'You are assigned to Week {selected_batch.batch_number}.'
        )
    else:
        messages.success(request,
            'Application submitted successfully! '
            'You are waiting for the next available batch.'
        )
    return redirect('my_internship_applications')
@login_required(login_url='login')
def my_internship_applications(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    applications = InternshipApplication.objects.filter(
        student=request.user
    ).select_related(
        'internship'
    ).order_by('-applied_at')
    return render(request,'LMSapp/my_internship_applications.html',
        {
            'applications': applications
        }
    )
@login_required(login_url='login')
def staff_internship_training(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    batches = InternshipBatch.objects.filter(
        assigned_staff=request.user
    ).select_related(
        'internship',
        'assigned_staff'
    ).prefetch_related(
        'applications__student'
    ).order_by('internship__title', 'batch_number')
    context = {'batches': batches,}
    return render(request,'LMSapp/staff_internship_training.html',
        context
    )

@login_required(login_url='login')
def upload_internship_material(request):

    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')

    batches = InternshipBatch.objects.filter(
        assigned_staff=request.user
    ).select_related('internship')

    if request.method == 'POST':

        batch_id = request.POST.get('batch')
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        material_file = request.FILES.get('material_file')
        video_url = request.POST.get('video_url', '').strip()

        # Check whether selected batch belongs to this staff
        batch = batches.filter(id=batch_id).first()

        if not batch:
            messages.error(request, 'Invalid batch selection.')
            return redirect('upload_internship_material')

        if not title:
            messages.error(request, 'Please enter material title.')
            return redirect('upload_internship_material')

        if not material_file and not video_url:
            messages.error(
                request,
                'Please upload a file or enter a video URL.'
            )
            return redirect('upload_internship_material')

        # Validate uploaded file
        if material_file:
            allowed_extensions = ['.pdf', '.doc', '.docx', '.ppt', '.pptx']
            file_name = material_file.name.lower()

            if not any(file_name.endswith(ext) for ext in allowed_extensions):
                messages.error(
                    request,
                    'Only PDF, DOC, DOCX, PPT and PPTX files are allowed.'
                )
                return redirect('upload_internship_material')

            if material_file.size > 10 * 1024 * 1024:
                messages.error(request, 'File size must be below 10 MB.')
                return redirect('upload_internship_material')

        InternshipLearningMaterial.objects.create(
            batch=batch,
            title=title,
            description=description,
            material_file=material_file,
            video_url=video_url,
            uploaded_by=request.user
        )

        messages.success(request, 'Learning material uploaded successfully!')
        return redirect('staff_internship_training')

    context = {
        'batches': batches
    }
    return render( request,'LMSapp/upload_internship_material.html',
        context
    )
@login_required(login_url='login')
def student_internship_training(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    batch_ids = InternshipApplication.objects.filter(
        student=request.user,
        batch__isnull=False
    ).values_list('batch_id', flat=True)

    batches = InternshipBatch.objects.filter(
        id__in=batch_ids
    ).select_related(
        'internship'
    ).prefetch_related(
        'learning_materials__uploaded_by',
        'projects'
    ).order_by('batch_number')
    context = {
        'batches': batches
    }
    return render(request,'LMSapp/student_internship_training.html',
        context
    )


@login_required(login_url='login')
def submit_internship_project(request, project_id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    project = get_object_or_404(
        InternshipProject.objects.select_related(
            'batch__internship'
        ),
        id=project_id,
        batch__in=InternshipBatch.objects.filter(
            internship__applications__student=request.user
        )
    )
    submission = InternshipProjectSubmission.objects.filter(
        project=project,
        student=request.user
    ).first()

    if request.method == 'POST':

        project_file = request.FILES.get('project_file')
        github_url = request.POST.get('github_url', '').strip()

        if not project_file and not github_url:
            messages.error(
                request,
                'Please upload your project ZIP or enter GitHub URL.'
            )
            return redirect(
                'submit_internship_project',
                project_id=project.id
            )

        if project_file:
            if not project_file.name.lower().endswith('.zip'):
                messages.error(request, 'Only ZIP files are allowed.')
                return redirect(
                    'submit_internship_project',
                    project_id=project.id
                )
            if project_file.size > 20 * 1024 * 1024:
                messages.error(request, 'ZIP file must be below 20 MB.')
                return redirect(
                    'submit_internship_project',
                    project_id=project.id
                )
        if submission and submission.status != 'SUBMITTED':
            messages.error(request,'Your project has already been reviewed. Contact your staff for resubmission.')
            return redirect('student_internship_training')
        if submission is None:
            submission = InternshipProjectSubmission(
                project=project,
                student=request.user
            )
        if project_file:
            submission.project_file = project_file
        submission.github_url = github_url
        submission.status = 'SUBMITTED'
        submission.save()
        messages.success(request,'Your internship project submitted successfully!')
        return redirect('student_internship_training')
    return render(request,'LMSapp/submit_internship_project.html',
        {
            'project': project,
            'submission': submission
        }
    )
@login_required(login_url='login')
def staff_internship_project_submissions(request):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    submissions = InternshipProjectSubmission.objects.filter(
        project__batch__assigned_staff=request.user
    ).select_related(
        'student',
        'project',
        'project__batch',
        'project__batch__internship'
    ).order_by('-submitted_at')

    context = {
        'submissions': submissions
    }
    return render(request,'LMSapp/staff_internship_project_submissions.html',
        context
    )
@login_required(login_url='login')
def review_internship_project(request, submission_id):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    submission = get_object_or_404(
        InternshipProjectSubmission.objects.select_related(
            'student',
            'project',
            'project__batch'
        ),
        id=submission_id,
        project__batch__assigned_staff=request.user
    )
    if request.method == 'POST':
        marks_value = request.POST.get('marks', '').strip()
        feedback = request.POST.get('feedback', '').strip()
        status = request.POST.get('status', '').strip()
        if not marks_value:
            messages.error(request, 'Please enter project marks.')
            return redirect(
                'review_internship_project',
                submission_id=submission.id
            )
        try:
            marks = int(marks_value)
        except ValueError:
            messages.error(request, 'Marks must be a number.')
            return redirect('review_internship_project',
                submission_id=submission.id
            )
        if marks < 0 or marks > 100:
            messages.error(request, 'Marks must be between 0 and 100.')
            return redirect('review_internship_project',
                submission_id=submission.id
            )
        allowed_statuses = ['REVIEWED', 'APPROVED', 'REJECTED']
        if status not in allowed_statuses:
            messages.error(request, 'Please select a valid status.')
            return redirect(
                'review_internship_project',
                submission_id=submission.id
            )
        submission.marks = marks
        submission.feedback = feedback
        submission.status = status
        submission.save()
        messages.success(request,'Project reviewed successfully!')
        return redirect('staff_internship_project_submissions')
    return render(request,'LMSapp/review_internship_project.html',
        {'submission': submission}
    )
@login_required(login_url='login')
def send_internship_completion_to_admin(request, submission_id):
    if not request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    if request.method != 'POST':
        return redirect('staff_internship_project_submissions')
    submission = get_object_or_404(
        InternshipProjectSubmission.objects.select_related(
            'student',
            'project',
            'project__batch'
        ),
        id=submission_id,
        project__batch__assigned_staff=request.user
    )
    if submission.status != 'APPROVED':
        messages.error(
            request,
            'Only approved projects can be sent to Admin.'
        )
        return redirect('staff_internship_project_submissions')
    if InternshipCompletionRequest.objects.filter(
        submission=submission
    ).exists():
        messages.warning(request,'Completion request has already been sent to Admin.')
        return redirect('staff_internship_project_submissions')
    InternshipCompletionRequest.objects.create(
        submission=submission,
        requested_by=request.user
    )
    messages.success(request,
        f'{submission.student.username} completion request sent to Admin successfully!'
    )
    return redirect('staff_internship_project_submissions')
@login_required(login_url='login')
def admin_internship_completion_requests(request):
    # Only Admin can access
    if not request.user.is_superuser:
        return redirect('dashboard')
    # Admin approve or reject request
    if request.method == 'POST':
        request_id = request.POST.get('request_id')
        action = request.POST.get('action')
        feedback = request.POST.get('admin_feedback', '').strip()
        completion_request = get_object_or_404(
            InternshipCompletionRequest.objects.select_related(
                'submission__student',
                'submission__project',
                'submission__project__batch',
                'requested_by'
            ),
            id=request_id
        )

        if completion_request.status != 'PENDING':
            messages.warning(
                request,
                'This request has already been reviewed.'
            )
            return redirect('admin_internship_completion_requests')

        if action not in ['APPROVED', 'REJECTED']:
            messages.error(request, 'Invalid review action.')
            return redirect('admin_internship_completion_requests')

        completion_request.status = action
        completion_request.admin_feedback = feedback
        completion_request.reviewed_by = request.user
        completion_request.reviewed_at = timezone.now()

        completion_request.save()

        messages.success(request,
            f'Internship completion request {action.lower()} successfully!'
        )

        return redirect('admin_internship_completion_requests')

    completion_requests = InternshipCompletionRequest.objects.select_related(
        'submission__student',
        'submission__project',
        'submission__project__batch',
        'submission__project__batch__internship',
        'requested_by',
        'reviewed_by'
    ).order_by('-requested_at')

    context = {
        'completion_requests': completion_requests
    }
    return render(request,'LMSapp/admin_internship_completion_requests.html',
        context
    )
@login_required(login_url='login')
def my_internship_certificates(request):

    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')

    certificates = InternshipCertificate.objects.filter(
        completion_request__submission__student=request.user,
        completion_request__status='APPROVED'
    ).select_related(
        'completion_request__submission__student',
        'completion_request__submission__project',
        'completion_request__submission__project__batch',
        'completion_request__submission__project__batch__internship',
        'issued_by'
    ).order_by('-issued_at')

    return render(
        request,
        'LMSapp/my_internship_certificates.html',
        {
            'certificates': certificates
        }
    )
@login_required(login_url='login')
def view_internship_certificate(request, certificate_id):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('dashboard')
    certificate = get_object_or_404(
        InternshipCertificate.objects.select_related(
            'completion_request__submission__student',
            'completion_request__submission__project',
            'completion_request__submission__project__batch__internship',
            'issued_by'
        ),
        id=certificate_id,
        completion_request__submission__student=request.user,
        completion_request__status='APPROVED'
    )
    return render(request,'LMSapp/internship_certificate_view.html',
        {
            'certificate': certificate
        }
    )