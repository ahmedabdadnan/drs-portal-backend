# المصادقة والهوية (AR)

## حدود الوحدة
- التطبيقات الأساسية: `users` و`companies`.
- تطبيقات النطاق المرتبطة: `projects` و`departments`.
- مصادقة الخدمات الداخلية: `ai_config/api`.

## نموذج الهوية
- كيان المستخدم: `apps.users.models.User`.
- آلية تسجيل الدخول: JWT عبر `PortalTokenObtainPairSerializer`.
- المصادقة الافتراضية للـ API: `VersionedJWTAuthentication` مع `SessionAuthentication`.
- إبطال الجلسات بشكل شامل: عبر `token_version` ومقارنته بقيمة قاعدة البيانات.

## عقد Claims في JWT
- يتم تضمين التالي في access وrefresh:
  - `token_version`
  - `roles` (تعيينات الأدوار النشطة مع نطاق/معرفات السياق)
  - `department_id`
  - `department_name`
- Claims المعتمدة صلاحيا:
  - `token_version` للإبطال.
- Claims معلوماتية:
  - `roles` و`department_id` و`department_name` (التحقق الفعلي للصلاحيات يتم من قاعدة البيانات عبر `PermissionService`).

## دورة حياة التوكن
- تسجيل الدخول: `/api/v1/users/auth/login/`.
- التجديد: `/api/v1/users/auth/refresh/`.
- تسجيل الخروج: `/api/v1/users/auth/logout/` (إنهاء على جهة العميل).
- تسجيل خروج جميع الجلسات: `/api/v1/users/auth/logout-all/` يزيد `token_version`.

## قرارات التقوية
- غير الـ superuser لا يمكنه إنشاء مستخدمين عبر API.
- تعديل الأقسام محصور بـ superuser.
- قائمة المستخدمين لغير الـ superuser مقيدة بنطاق شركات العضوية النشطة.
- مصادقة الـ bearer الداخلية للـ orchestrator أصبحت تدعم تدوير عدة توكنات (`ORCHESTRATOR_INTERNAL_TOKENS`) مع مقارنة ثابتة الزمن.

## دليل تشغيلي
### إبطال جميع جلسات مستخدم
1. استدعِ `POST /api/v1/users/auth/logout-all/`.
2. تحقق من زيادة `token_version` في قاعدة البيانات.
3. تأكد أن التوكنات القديمة أصبحت مرفوضة.

### تدوير توكن الخدمة الداخلية
1. أضف التوكن الجديد في `ORCHESTRATOR_INTERNAL_TOKENS` مع القديم.
2. أعد تشغيل الخدمات.
3. حدّث التوكن في خدمة orchestrator.
4. احذف التوكن القديم من البيئة ثم أعد التشغيل.

