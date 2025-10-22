from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone
from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError
from datetime import timedelta

# ----------------------------- User Manager ---------------------------------
class CustomUserManager(BaseUserManager):
    def create_user(self, email, mobile_number, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        if not mobile_number:
            raise ValueError("The Mobile Number field must be set")

        email = self.normalize_email(email)
        user = self.model(email=email, mobile_number=mobile_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, mobile_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("user_type", CustomUser.UserTypes.MASTER_ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, mobile_number, password, **extra_fields)


# ----------------------------- Custom User ----------------------------------
class CustomUser(AbstractBaseUser, PermissionsMixin):
    class UserTypes(models.TextChoices):
        MASTER_ADMIN = "MASTER_ADMIN", "Master Admin"
        VSRE_OWNER = "VSRE_OWNER", "VSRE Owner"
        VSRE_MANAGER = "VSRE_MANAGER", "VSRE Manager"
        VSRE_REPORT_MANAGER = "VSRE_REPORT_MANAGER", "VSRE Report Manager"
        VSRE_STAFF = "VSRE_STAFF", "VSRE Staff"
        CUSTOMER = "CUSTOMER", "Customer"

    email = models.EmailField(unique=True)
    mobile_number = models.CharField(
        max_length=15,
        unique=True,
        validators=[RegexValidator(r"^\+?1?\d{9,15}$", "Enter a valid mobile number.")],
    )
    first_name = models.CharField(max_length=30)
    last_name = models.CharField(max_length=30)
    date_of_birth = models.DateField(null=True, blank=True)

    user_type = models.CharField(
        max_length=20, choices=UserTypes.choices, default=UserTypes.CUSTOMER
    )

    # Common fields
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_updated = models.DateTimeField(auto_now=True)

    profile_picture = models.CharField(max_length=255, blank=True, null=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=50, blank=True)
    country = models.CharField(max_length=50, blank=True)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["mobile_number", "first_name", "last_name"]

    class Meta:
        db_table = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_user_type_display()})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    # ---------------- Role helpers ----------------
    @property
    def is_master_admin(self):
        return self.user_type == self.UserTypes.MASTER_ADMIN

    @property
    def is_vsre_owner(self):
        return self.user_type == self.UserTypes.VSRE_OWNER

    @property
    def is_vsre_manager(self):
        return self.user_type == self.UserTypes.VSRE_MANAGER

    @property
    def is_vsre_report_manager(self):
        return self.user_type == self.UserTypes.VSRE_REPORT_MANAGER

    @property
    def is_vsre_staff(self):
        return self.user_type == self.UserTypes.VSRE_STAFF

    @property
    def is_customer(self):
        return self.user_type == self.UserTypes.CUSTOMER


# ----------------------------- Profiles -----------------------
# VSRE Owner Profile
class VSREOwnerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="owner_profile")
    company_name = models.CharField(max_length=100)
    gst_number = models.CharField(max_length=20, blank=True, null=True)
    subscription_type = models.CharField(
        max_length=20,
        choices=[("subscription", "Subscription"), ("pay_per_use", "Pay Per Use")],
        default="subscription"
    )
    active_plan = models.ForeignKey("billing.Plan", on_delete=models.SET_NULL, null=True, blank=True)
    plan_expiry = models.DateTimeField(null=True, blank=True)
    remaining_credits = models.IntegerField(default=0)

    class Meta:
        db_table = "vsre_owner_profiles"
        verbose_name = "VSRE Owner Profile"
        verbose_name_plural = "VSRE Owner Profiles"

    def __str__(self):
        return f"{self.user.get_full_name()} - Owner Profile"

# VSRE Manager Profile
class VSREManagerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="manager_profile")
    owner = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="owner_managers")
    assigned_properties = models.IntegerField(default=0)

    class Meta:
        db_table = "vsre_manager_profiles"
        verbose_name = "VSRE Manager Profile"
        verbose_name_plural = "VSRE Manager Profiles"

    def __str__(self):
        return f"{self.user.get_full_name()} - Manager Profile"

# VSRE Staff Profile
class VSREStaffProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="staff_profile")
    manager = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="manager_staffs")
    role_title = models.CharField(max_length=50)
    shift_start = models.TimeField(null=True, blank=True)
    shift_end = models.TimeField(null=True, blank=True)

    class Meta:
        db_table = "vsre_staff_profiles"
        verbose_name = "VSRE Staff Profile"
        verbose_name_plural = "VSRE Staff Profiles"

    def __str__(self):
        return f"{self.user.get_full_name()} - Staff Profile"

# Customer Profile
class CustomerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="customer_profile")
    referred_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name="referrals")
    total_bookings = models.IntegerField(default=0)
    favorite_venue = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        db_table = "customer_profiles"
        verbose_name = "Customer Profile"
        verbose_name_plural = "Customer Profiles"

    def __str__(self):
        return f"{self.user.get_full_name()} - Customer Profile"

# ----------------------------- User Subscription -----------------------
class PricingModel(models.Model):
    name = models.CharField(max_length=50) 
    is_subscription_plan = models.BooleanField(default=False)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    duration_days = models.PositiveIntegerField(blank=True, null=True)
    max_venues = models.IntegerField(default=1)
    max_services = models.IntegerField(default=1)
    max_resources = models.IntegerField(default=1)

    class Meta:
        db_table = "pricing_models"
        verbose_name = "Pricing Model"
        verbose_name_plural = "Pricing Models"

    def __str__(self):
        return self.name

class PlanModels(models.Model):
    user = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(PricingModel, on_delete=models.CASCADE)
    start_date = models.DateTimeField(blank=True, null=True)
    end_date = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "plan_models"
        verbose_name = "Plan Model"
        verbose_name_plural = "Plan Models"

    def clean(self):
        # Example validation: only specific users can have subscriptions
        if self.plan.is_subscription_plan and self.user.user_type != CustomUser.UserTypes.VSRE_OWNER:
            raise ValidationError("Only VSRE Owner users can have subscription plans.")

    def save(self, *args, **kwargs):
        self.clean()

        # Set start date if not already set
        if not self.start_date:
            self.start_date = timezone.now()

        # If it's a subscription plan, calculate end_date
        if self.plan.is_subscription_plan:
            if not self.plan.duration_days:
                raise ValidationError("Subscription plan must have a duration.")
            self.end_date = self.start_date + timedelta(days=self.plan.duration_days)
            # Active only if within valid duration
            self.is_active = self.start_date <= timezone.now() <= self.end_date
        else:
            # Pay-per-instance plan — no duration or expiry
            self.end_date = None
            self.is_active = True  # active until payment is processed per instance

        super().save(*args, **kwargs)

    def __str__(self):
        plan_type = "Subscription" if self.plan.is_subscription_plan else "Pay Per Instance"
        return f"{self.user.email} - {self.plan.name} ({plan_type})"