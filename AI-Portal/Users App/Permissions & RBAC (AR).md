# الصلاحيات وRBAC (AR)

## كيانات RBAC الأساسية
- `Permission(code, module, scope, is_active, description)`
- `Role`
- `RolePermission(role, permission)`
- `RoleAssignment(user, role, scope, company/project/department, is_active)`
- `DirectPermissionGrant(user, permission, scope, is_grant, company/project/department)`

## قواعد النطاق (مطبقة فعليا)
- `system`: لا يسمح بـ company/project/department.
- `company`: يجب وجود company فقط.
- `project`: يجب وجود project فقط.
- `department`: يجب وجود department فقط.

التحقق مفعل في:
- `RoleAssignment.clean()`
- `DirectPermissionGrant.clean()`

كما أن الـ serializers تستدعي `full_clean()` لرفض payload غير الصحيح مبكرا.

## تصنيف الأدوار المقترح
- مشرف المنصة (System Admin)
- مشرف الشركة (Company Admin)
- مشرف المشروع (Project Admin)
- قائد القسم (Department Lead)
- أدوار مراقبة/قراءة (Auditor/Viewer)

## حوكمة كتالوج الصلاحيات
- صيغة التسمية: `<domain>.<resource>.<action>`.
- البذر (Seeding):
  - `users.0005_seed_ai_config_permissions`
  - `users.0006_seed_core_permissions`
- فحص التوافق:
  - `python manage.py check_permission_catalog`
  - يفشل عند وجود صلاحيات مستخدمة في API وغير موجودة في الكتالوج.

## مصفوفة الدور -> الصلاحية (خط أساس)
- System Admin:
  - `users.*`, `companies.*`, `projects.*`, `documents.*` وصلاحيات قراءة الحالة.
- Company Admin:
  - عمليات نطاق الشركة ضمن سياق المستأجر.
- Project Admin:
  - `projects.membership.manage`, `projects.access.manage` ضمن نطاق المشروع.

## مسار الإنفاذ
1. الـ View يستخدم `HasCodePermission`.
2. يتم التحقق عبر `PermissionService`.
3. المطابقة حسب السياق:
   - direct deny أولا
   - role allow حسب النطاق
   - التحقق من العضوية النشطة في الشركة/المشروع
   - direct allow كمسار احتياطي

## مصفوفة الوصول إلى نقاط النهاية (الجزء الأساسي)
| مجموعة المسارات | الصلاحية المطلوبة | الأدوار المستهدفة |
|---|---|---|
| `/api/v1/users/users/*` | `users.manage` | مشرف المنصة |
| `/api/v1/users/roles/*` | `users.role.manage` | مشرف المنصة |
| `/api/v1/users/permissions/*`, `/role-permissions/*` | `users.permission.manage` | مشرف المنصة |
| `/api/v1/users/role-assignments/*` | `users.role.assign` | مشرف المنصة / مسؤول IAM مفوض |
| `/api/v1/users/direct-permission-grants/*` | `users.permission.grant` | مشرف المنصة / مسؤول IAM مفوض |
| `/api/v1/companies/companies/*` | `companies.manage` | مشرف المنصة / مشرف الشركة (ضمن نطاق المستأجر) |
| `/api/v1/companies/company-memberships/*` | `companies.membership.manage` | مشرف الشركة |
| `/api/v1/projects/projects/*` | `projects.manage` | مشرف الشركة / مشرف المشروع (ضمن النطاق) |

## ملاحظات تقوية
- وجود `permission_code` في الـ View لا يكفي وحده للأمان متعدد المستأجرين.
- يجب تطبيق `get_queryset()` مقيد بالمستأجر مع فحوصات على مستوى الكائن.
- نقاط الحساسية (`role-assignments`, `direct-permission-grants`) تحتاج ضبط صلاحيات صارم وتدقيق.

