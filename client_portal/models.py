from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from hello.models import Client, Case, Document, Invoice, Appointment
import os


class ClientProfile(models.Model):
    """Расширенный профиль клиента"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='client_profile')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='profiles')

    # Контактные данные
    phone = models.CharField("Телефон", max_length=20, blank=True)
    alternative_phone = models.CharField("Доп. телефон", max_length=20, blank=True)

    # Настройки уведомлений
    email_notifications = models.BooleanField("Email уведомления", default=True)
    sms_notifications = models.BooleanField("SMS уведомления", default=False)
    telegram_notifications = models.BooleanField("Telegram уведомления", default=False)

    # Безопасность
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    last_activity = models.DateTimeField(auto_now=True)

    # Аватар
    avatar = models.ImageField("Аватар", upload_to='avatars/%Y/%m/', blank=True, null=True)

    # Метаданные
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Профиль клиента"
        verbose_name_plural = "Профили клиентов"

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.client}"

    def get_unread_messages_count(self):
        """Количество непрочитанных сообщений"""
        from .models import ClientMessage
        return ClientMessage.objects.filter(
            case__client=self.client,
            is_read=False
        ).exclude(sender=self.user).count()

    def get_active_cases_count(self):
        """Количество активных дел"""
        return self.client.cases.filter(
            status__in=['new', 'in_progress', 'in_court']
        ).count()


class ConsultationRequest(models.Model):
    """Заявка на консультацию"""
    STATUS_CHOICES = [
        ('new', 'Новая'),
        ('processed', 'Обработана'),
        ('contacted', 'Связались'),
        ('rejected', 'Отклонена'),
    ]

    full_name = models.CharField("ФИО", max_length=200)
    phone = models.CharField("Телефон", max_length=20)
    email = models.EmailField("Email")
    case_type = models.CharField("Тип дела", max_length=100)
    description = models.TextField("Описание ситуации")
    preferred_time = models.CharField("Удобное время", max_length=100, blank=True)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='new')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField("Заметки", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Заявка на консультацию"
        verbose_name_plural = "Заявки на консультацию"

    def __str__(self):
        return f"{self.full_name} - {self.case_type}"


class ClientMessage(models.Model):
    """Чат между клиентом и юристом"""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='client_messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField("Сообщение")

    # Вложения
    file = models.FileField("Файл", upload_to='client_messages/%Y/%m/%d/', blank=True, null=True)
    file_name = models.CharField("Имя файла", max_length=255, blank=True)
    file_size = models.IntegerField("Размер файла", blank=True, null=True)

    # Статус
    is_read = models.BooleanField("Прочитано", default=False)
    read_at = models.DateTimeField("Дата прочтения", null=True, blank=True)

    # Важность
    is_important = models.BooleanField("Важное", default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ['-created_at']

    def __str__(self):
        return f"Сообщение от {self.sender.get_full_name()}"

    def save(self, *args, **kwargs):
        if self.file and not self.file_name:
            self.file_name = os.path.basename(self.file.name)
            if self.file.size:
                self.file_size = self.file.size
        super().save(*args, **kwargs)

    def mark_as_read(self):
        """Отметить сообщение как прочитанное"""
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])


class Notification(models.Model):
    """Система уведомлений"""
    NOTIFICATION_TYPES = [
        ('case_update', 'Обновление по делу'),
        ('new_message', 'Новое сообщение'),
        ('document_added', 'Добавлен документ'),
        ('invoice_created', 'Новый счет'),
        ('payment_received', 'Поступила оплата'),
        ('appointment', 'Напоминание о встрече'),
        ('system', 'Системное уведомление'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='client_notifications')
    notification_type = models.CharField("Тип", max_length=50, choices=NOTIFICATION_TYPES)
    title = models.CharField("Заголовок", max_length=200)
    message = models.TextField("Сообщение")

    # Ссылка на связанный объект
    content_type = models.CharField(max_length=50, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    object_url = models.CharField(max_length=500, blank=True)

    # Статус
    is_read = models.BooleanField("Прочитано", default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_notification_type_display()}: {self.title}"

    def mark_as_read(self):
        self.is_read = True
        self.read_at = timezone.now()
        self.save(update_fields=['is_read', 'read_at'])


class FavoriteDocument(models.Model):
    """Избранные документы клиента"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorite_documents')
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'document']
        ordering = ['-created_at']


class ClientNote(models.Model):
    """Личные заметки клиента"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='client_notes')
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='client_notes', null=True, blank=True)
    title = models.CharField("Заголовок", max_length=200)
    content = models.TextField("Содержание")
    color = models.CharField("Цвет", max_length=20, default='yellow')
    pinned = models.BooleanField("Закреплено", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Заметка"
        verbose_name_plural = "Заметки"
        ordering = ['-pinned', '-updated_at']

    def __str__(self):
        return self.title


class CaseUpdate(models.Model):
    """Обновления по делу для клиента"""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='updates')
    title = models.CharField("Заголовок", max_length=200)
    description = models.TextField("Описание")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    important = models.BooleanField("Важное", default=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Обновление по делу"
        verbose_name_plural = "Обновления по делам"

    def __str__(self):
        return self.title