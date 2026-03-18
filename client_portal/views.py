from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count, Sum, F
from django.utils import timezone
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.conf import settings
from django.views.decorators.http import require_POST
from datetime import datetime, timedelta
import json
import os

from .models import (
    ClientProfile, ConsultationRequest, ClientMessage, Notification,
    FavoriteDocument, ClientNote, CaseUpdate
)
from .forms import (
    ConsultationForm, ClientRegistrationForm, ClientLoginForm,
    ClientMessageForm, ClientProfileForm, PasswordChangeCustomForm,
    ClientNoteForm, ContactForm, DocumentUploadForm
)
from .decorators import client_required
from hello.models import Case, Document, Invoice, Appointment, Client, User, Payment


def home(request):
    """Главная страница"""
    if request.user.is_authenticated and hasattr(request.user, 'client_profile'):
        return redirect('client_dashboard')
    return render(request, 'client_portal/home.html')


def services(request):
    """Страница услуг"""
    services_list = [
        {
            'title': 'Гражданские дела',
            'icon': 'fas fa-balance-scale',
            'description': 'Защита ваших гражданских прав, взыскание долгов, защита прав потребителей',
            'details': ['Взыскание долгов', 'Защита прав потребителей', 'Жилищные споры', 'Трудовые споры']
        },
        {
            'title': 'Уголовные дела',
            'icon': 'fas fa-gavel',
            'description': 'Защита на всех стадиях уголовного процесса, адвокат по уголовным делам',
            'details': ['Защита подозреваемых', 'Защита потерпевших', 'Апелляционные жалобы', 'УДО']
        },
        {
            'title': 'Семейные дела',
            'icon': 'fas fa-heart',
            'description': 'Расторжение брака, раздел имущества, алименты, определение места жительства детей',
            'details': ['Развод', 'Раздел имущества', 'Алименты', 'Определение порядка общения с детьми']
        },
        {
            'title': 'Наследственные дела',
            'icon': 'fas fa-landmark',
            'description': 'Оформление наследства, оспаривание завещания, раздел наследственного имущества',
            'details': ['Оформление наследства', 'Оспаривание завещания', 'Признание наследника недостойным']
        },
        {
            'title': 'Банкротство',
            'icon': 'fas fa-chart-line',
            'description': 'Банкротство физических и юридических лиц, защита от кредиторов',
            'details': ['Банкротство физических лиц', 'Банкротство ИП', 'Банкротство ООО']
        },
        {
            'title': 'Недвижимость',
            'icon': 'fas fa-home',
            'description': 'Сопровождение сделок с недвижимостью, земельные споры, разрешение строительства',
            'details': ['Купля-продажа', 'Ипотека', 'Дарение', 'Наследование недвижимости']
        },
    ]
    return render(request, 'client_portal/services.html', {'services': services_list})


def about(request):
    """О компании"""
    team = [
        {'name': 'Иванов Иван', 'position': 'Управляющий партнер', 'experience': '15 лет'},
        {'name': 'Петрова Анна', 'position': 'Старший юрист', 'experience': '10 лет'},
        {'name': 'Сидоров Алексей', 'position': 'Юрист по уголовным делам', 'experience': '8 лет'},
        {'name': 'Кузнецова Мария', 'position': 'Семейный юрист', 'experience': '12 лет'},
    ]
    stats = {
        'cases_won': 1500,
        'years_experience': 10,
        'clients': 2500,
        'success_rate': 95,
    }
    return render(request, 'client_portal/about.html', {'team': team, 'stats': stats})


def contact(request):
    """Контакты"""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            messages.success(request, 'Ваше сообщение отправлено! Мы свяжемся с вами в ближайшее время.')
            return redirect('contact')
    else:
        form = ContactForm()

    contacts = {
        'address': 'г. Москва, ул. Тверская, д. 10, офис 305',
        'phone': '+7 (495) 123-45-67',
        'email': 'info@jurist-help.ru',
        'work_hours': 'Пн-Пт: 9:00-18:00, Сб: 10:00-15:00',
    }
    return render(request, 'client_portal/contact.html', {'form': form, 'contacts': contacts})


def consultation(request):
    """Заявка на консультацию"""
    if request.method == 'POST':
        form = ConsultationForm(request.POST)
        if form.is_valid():
            consultation_request = form.save()
            messages.success(request, 'Ваша заявка принята! Мы свяжемся с вами в течение 24 часов.')
            return redirect('consultation')
    else:
        form = ConsultationForm()
    return render(request, 'client_portal/consultation.html', {'form': form})


def select_login_type(request):
    """Страница выбора типа входа"""
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')
        return redirect('client_dashboard')
    return render(request, 'client_portal/auth/select_login.html')


def login_redirect(request):
    """Редирект после входа"""
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('dashboard')
        return redirect('client_dashboard')
    return redirect('select_login_type')


def client_login(request):
    """Вход в личный кабинет"""
    if request.user.is_authenticated:
        if hasattr(request.user, 'client_profile'):
            return redirect('client_dashboard')
        return redirect('home')

    if request.method == 'POST':
        form = ClientLoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            remember_me = form.cleaned_data.get('remember_me', False)

            user = None
            if '@' in username:
                try:
                    user_obj = User.objects.get(email=username)
                    user = authenticate(request, username=user_obj.username, password=password)
                except User.DoesNotExist:
                    pass
            else:
                user = authenticate(request, username=username, password=password)

            if user is not None:
                if hasattr(user, 'client_profile'):
                    login(request, user)
                    if not remember_me:
                        request.session.set_expiry(0)
                    messages.success(request, f'Добро пожаловать, {user.first_name}!')
                    return redirect('client_dashboard')
                else:
                    messages.error(request, 'У вас нет доступа к личному кабинету клиента.')
            else:
                messages.error(request, 'Неверный логин/email или пароль.')
    else:
        form = ClientLoginForm()

    return render(request, 'client_portal/auth/login.html', {'form': form})


def client_register(request):
    """Регистрация клиента"""
    if request.user.is_authenticated:
        return redirect('client_dashboard')

    if request.method == 'POST':
        form = ClientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            client = Client.objects.create(
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                email=form.cleaned_data['email'],
                phone=form.cleaned_data['phone']
            )
            ClientProfile.objects.create(
                user=user,
                client=client,
                phone=form.cleaned_data['phone']
            )
            login(request, user)
            messages.success(request, 'Регистрация успешна! Добро пожаловать в личный кабинет.')
            return redirect('client_dashboard')
    else:
        form = ClientRegistrationForm()

    return render(request, 'client_portal/auth/register.html', {'form': form})


def custom_logout(request):
    """Выход из системы"""
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы')
    return redirect('home')


@login_required
def client_dashboard(request):
    """Главная личного кабинета"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        client = profile.client

        cases = Case.objects.filter(client=client)
        active_cases = cases.filter(status__in=['new', 'in_progress', 'awaiting_documents', 'in_court'])

        total_cases = cases.count()
        active_count = active_cases.count()
        completed_count = cases.filter(status='completed').count()

        recent_documents = Document.objects.filter(client=client).order_by('-created_at')[:5]
        upcoming_appointments = Appointment.objects.filter(
            client=client, start_time__gte=timezone.now()
        ).order_by('start_time')[:5]
        unpaid_invoices = Invoice.objects.filter(
            client=client, status__in=['sent', 'overdue']
        ).exclude(paid_amount__gte=F('total_amount'))[:5]
        unread_messages = ClientMessage.objects.filter(
            case__in=cases, is_read=False
        ).exclude(sender=request.user).count()

        favorites = FavoriteDocument.objects.filter(user=request.user).values_list('document_id', flat=True)
        for doc in recent_documents:
            doc.is_favorite = doc.id in favorites

        context = {
            'profile': profile,
            'client': client,
            'cases': cases,
            'active_cases': active_cases,
            'recent_documents': recent_documents,
            'upcoming_appointments': upcoming_appointments,
            'unpaid_invoices': unpaid_invoices,
            'total_cases': total_cases,
            'active_cases_count': active_count,
            'completed_cases_count': completed_count,
            'unread_messages_count': unread_messages,
        }
        return render(request, 'client_portal/dashboard.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def client_cases(request):
    """Список дел клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client).select_related('responsible')

        status_filter = request.GET.get('status', '')
        if status_filter:
            cases = cases.filter(status=status_filter)

        search_query = request.GET.get('search', '')
        if search_query:
            cases = cases.filter(
                Q(title__icontains=search_query) |
                Q(case_number__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        paginator = Paginator(cases, 12)
        page = request.GET.get('page', 1)
        cases_page = paginator.get_page(page)

        total_cases = cases.count()
        in_progress_count = cases.filter(status='in_progress').count()
        in_court_count = cases.filter(status='in_court').count()
        completed_count = cases.filter(status='completed').count()

        context = {
            'cases': cases_page,
            'paginator': paginator,
            'status_filter': status_filter,
            'search_query': search_query,
            'total_cases': total_cases,
            'in_progress_count': in_progress_count,
            'in_court_count': in_court_count,
            'completed_count': completed_count,
            'case_statuses': Case.STATUS_CHOICES,
        }
        return render(request, 'client_portal/cases/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def case_detail(request, pk):
    """Детальная информация о деле"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        case = get_object_or_404(Case, pk=pk, client=profile.client)

        documents = Document.objects.filter(case=case).order_by('-created_at')
        appointments = Appointment.objects.filter(case=case).order_by('start_time')
        invoices = Invoice.objects.filter(case=case).order_by('-issued_date')
        messages_list = ClientMessage.objects.filter(case=case).order_by('-created_at')

        ClientMessage.objects.filter(
            case=case, is_read=False
        ).exclude(sender=request.user).update(is_read=True, read_at=timezone.now())

        if request.method == 'POST':
            form = ClientMessageForm(request.POST, request.FILES)
            if form.is_valid():
                message = form.save(commit=False)
                message.case = case
                message.sender = request.user
                message.save()
                messages.success(request, 'Сообщение отправлено!')
                return redirect('client_case_detail', pk=pk)
        else:
            form = ClientMessageForm()

        context = {
            'case': case,
            'documents': documents,
            'appointments': appointments,
            'invoices': invoices,
            'messages': messages_list,
            'message_form': form,
            'today': timezone.now().date(),
        }
        return render(request, 'client_portal/cases/detail.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def client_documents(request):
    """Документы клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        documents = Document.objects.filter(client=profile.client).order_by('-created_at')

        doc_type = request.GET.get('type', '')
        if doc_type:
            documents = documents.filter(document_type=doc_type)

        search_query = request.GET.get('search', '')
        if search_query:
            documents = documents.filter(
                Q(title__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        favorites = FavoriteDocument.objects.filter(user=request.user).values_list('document_id', flat=True)
        for doc in documents:
            doc.is_favorite = doc.id in favorites

        paginator = Paginator(documents, 12)
        page = request.GET.get('page', 1)
        documents_page = paginator.get_page(page)

        context = {
            'documents': documents_page,
            'paginator': paginator,
            'doc_type': doc_type,
            'search_query': search_query,
            'favorites': favorites,
            'document_types': Document.DOCUMENT_TYPES,
        }
        return render(request, 'client_portal/documents/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def upload_document(request):
    """Загрузка документа клиентом"""
    try:
        profile = ClientProfile.objects.get(user=request.user)

        if request.method == 'POST':
            form = DocumentUploadForm(request.POST, request.FILES)
            if form.is_valid():
                document = form.save(commit=False)
                document.client = profile.client
                document.uploaded_by = request.user
                document.save()

                messages.success(request, 'Документ успешно загружен!')
                return redirect('client_documents')
        else:
            form = DocumentUploadForm()

        # Если GET запрос, перенаправляем на список документов
        return redirect('client_documents')

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден')
        return redirect('client_home')


@login_required
def client_calendar(request):
    """Календарь событий клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        client = profile.client

        # Получаем все встречи клиента
        appointments = Appointment.objects.filter(client=client).order_by('start_time')

        context = {
            'profile': profile,
            'client': client,
            'appointments': appointments,
        }
        return render(request, 'client_portal/calendar.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден')
        return redirect('client_home')

@login_required
def client_invoices(request):
    """Счета клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        invoices = Invoice.objects.filter(client=profile.client).order_by('-issued_date')

        status_filter = request.GET.get('status', '')
        if status_filter:
            invoices = invoices.filter(status=status_filter)

        total_amount = invoices.aggregate(total=Sum('total_amount'))['total'] or 0
        total_paid = invoices.aggregate(total=Sum('paid_amount'))['total'] or 0
        total_due = total_amount - total_paid

        paid_count = invoices.filter(status='paid').count()
        sent_count = invoices.filter(status='sent').count()
        overdue_count = invoices.filter(status='overdue').count()
        draft_count = invoices.filter(status='draft').count()

        context = {
            'invoices': invoices,
            'status_filter': status_filter,
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_due': total_due,
            'paid_count': paid_count,
            'sent_count': sent_count,
            'overdue_count': overdue_count,
            'draft_count': draft_count,
            'invoice_statuses': Invoice.STATUS_CHOICES,
        }
        return render(request, 'client_portal/invoices/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def pay_invoice(request, pk):
    """Страница оплаты счета"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        invoice = get_object_or_404(Invoice, pk=pk, client=profile.client)

        if invoice.status == 'paid':
            messages.warning(request, 'Этот счет уже оплачен')
            return redirect('client_invoices')

        context = {
            'invoice': invoice,
            'profile': profile,
            'payment_methods': [
                {'id': 'card', 'name': 'Банковская карта', 'icon': 'fa-credit-card'},
                {'id': 'sbp', 'name': 'СБП', 'icon': 'fa-qrcode'},
                {'id': 'cash', 'name': 'Наличные в офисе', 'icon': 'fa-money-bill'},
            ]
        }
        return render(request, 'client_portal/invoices/pay.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден')
        return redirect('home')


@login_required
@require_POST
def process_payment(request, pk):
    """Обработка платежа (имитация)"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        invoice = get_object_or_404(Invoice, pk=pk, client=profile.client)

        # Имитация успешной оплаты
        invoice.status = 'paid'
        invoice.paid_amount = invoice.total_amount
        invoice.save()

        Payment.objects.create(
            invoice=invoice,
            amount=invoice.total_amount,
            payment_method=request.POST.get('payment_method', 'card'),
            transaction_id=f"DEMO-{timezone.now().timestamp()}",
            status='success',
            payment_date=timezone.now()
        )

        messages.success(request, f'Счет №{invoice.invoice_number} успешно оплачен!')
        return redirect('payment_success', pk=invoice.id)

    except Exception as e:
        messages.error(request, f'Ошибка при оплате: {str(e)}')
        return redirect('client_invoices')


@login_required
def payment_success(request, pk):
    """Страница успешной оплаты"""
    invoice = get_object_or_404(Invoice, pk=pk)
    return render(request, 'client_portal/invoices/success.html', {'invoice': invoice})


@login_required
def payment_cancel(request, pk):
    """Страница отмены оплаты"""
    invoice = get_object_or_404(Invoice, pk=pk)
    return render(request, 'client_portal/invoices/cancel.html', {'invoice': invoice})


@login_required
def client_messages(request):
    """Сообщения клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client)

        latest_messages = []
        for case in cases:
            last_msg = ClientMessage.objects.filter(case=case).order_by('-created_at').first()
            if last_msg:
                unread_count = ClientMessage.objects.filter(
                    case=case, is_read=False
                ).exclude(sender=request.user).count()
                latest_messages.append({
                    'case': case,
                    'last_message': last_msg,
                    'unread_count': unread_count,
                    'messages_count': ClientMessage.objects.filter(case=case).count()
                })

        latest_messages.sort(key=lambda x: x['last_message'].created_at, reverse=True)

        context = {
            'latest_messages': latest_messages,
            'unread_count': ClientMessage.objects.filter(
                case__in=cases, is_read=False
            ).exclude(sender=request.user).count(),
        }
        return render(request, 'client_portal/messages/list.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def client_profile(request):
    """Профиль клиента"""
    try:
        profile = ClientProfile.objects.get(user=request.user)

        if request.method == 'POST':
            user = request.user
            user.first_name = request.POST.get('first_name', user.first_name)
            user.last_name = request.POST.get('last_name', user.last_name)
            user.email = request.POST.get('email', user.email)
            user.save()

            client = profile.client
            client.first_name = request.POST.get('first_name', client.first_name)
            client.last_name = request.POST.get('last_name', client.last_name)
            client.email = request.POST.get('email', client.email)
            client.phone = request.POST.get('phone', client.phone)
            client.address = request.POST.get('address', client.address)
            client.save()

            profile.notifications_enabled = request.POST.get('email_notifications') == 'on'
            profile.save()

            messages.success(request, 'Профиль успешно обновлен!')
            return redirect('client_profile')

        context = {
            'profile': profile,
            'client': profile.client,
        }
        return render(request, 'client_portal/profile.html', context)

    except ClientProfile.DoesNotExist:
        messages.error(request, 'Профиль клиента не найден.')
        return redirect('home')


@login_required
def upload_avatar(request):
    """Загрузка аватара пользователя"""
    if request.method == 'POST' and request.FILES.get('avatar'):
        try:
            profile = ClientProfile.objects.get(user=request.user)
            profile.avatar = request.FILES['avatar']
            profile.save()
            messages.success(request, 'Аватар успешно обновлен')
        except ClientProfile.DoesNotExist:
            messages.error(request, 'Профиль не найден')
        except Exception as e:
            messages.error(request, f'Ошибка при загрузке: {str(e)}')

    return redirect('client_profile')


@login_required
def change_password(request):
    """Смена пароля пользователя"""
    if request.method == 'POST':
        current = request.POST.get('current_password')
        new = request.POST.get('new_password')
        confirm = request.POST.get('confirm_password')

        user = request.user

        # Проверка текущего пароля
        if not user.check_password(current):
            messages.error(request, 'Текущий пароль введен неверно')
            return redirect('client_profile')

        # Проверка совпадения новых паролей
        if new != confirm:
            messages.error(request, 'Новые пароли не совпадают')
            return redirect('client_profile')

        # Смена пароля
        user.set_password(new)
        user.save()

        # Перенаправление на страницу входа
        messages.success(request, 'Пароль успешно изменен. Пожалуйста, войдите снова.')
        return redirect('client_login')

    return redirect('client_profile')


@login_required
@require_POST
def delete_account(request):
    """Удаление аккаунта пользователя"""
    try:
        user = request.user

        # Проверка пароля
        password = request.POST.get('password')
        if not user.check_password(password):
            messages.error(request, 'Неверный пароль')
            return redirect('client_profile')

        # Удаляем связанные данные
        if hasattr(user, 'client_profile'):
            profile = user.client_profile
            client = profile.client

            # Опционально: удаляем или архивируем связанные данные
            # ClientMessage.objects.filter(sender=user).delete()
            # и т.д.

            profile.delete()

        # Удаляем пользователя
        user.delete()

        messages.success(request, 'Ваш аккаунт успешно удален')
        return redirect('home')

    except Exception as e:
        messages.error(request, f'Ошибка при удалении аккаунта: {str(e)}')
        return redirect('client_profile')

@login_required
def check_new_messages(request):
    """API для проверки новых сообщений"""
    try:
        profile = ClientProfile.objects.get(user=request.user)
        cases = Case.objects.filter(client=profile.client)

        unread_count = ClientMessage.objects.filter(
            case__in=cases, is_read=False
        ).exclude(sender=request.user).count()

        return JsonResponse({'unread_count': unread_count, 'has_new': unread_count > 0})
    except:
        return JsonResponse({'unread_count': 0, 'has_new': False})