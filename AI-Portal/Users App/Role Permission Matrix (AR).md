# مصفوفة الدور والصلاحيات (AR)

## الأدوار القياسية
| الدور | النطاق | الهدف |
|---|---|---|
| `system_admin` | system | إدارة المنصة بالكامل وحوكمة IAM |
| `company_admin` | company | إدارة المستأجر ضمن شركته |
| `project_admin` | project | إدارة المشروع وعضوياته |
| `department_lead` | department | عمليات ضمن نطاق القسم |
| `auditor_viewer` | company/project | وصول قرائي للتدقيق والحوكمة |
| `service_orchestrator` | internal | مستهلك خدمة-إلى-خدمة لنقاط ai_config الداخلية |

## عائلات الصلاحيات لكل دور
| الدور | عائلات الصلاحيات |
|---|---|
| `system_admin` | `users.*`, `companies.*`, `projects.*`, `documents.*` وصلاحيات قراءة الحالة |
| `company_admin` | `companies.membership.manage`, `companies.certification.manage`, `projects.manage`, `projects.membership.manage`, `documents.*`, `ingestion.*` ضمن نطاق الشركة |
| `project_admin` | `projects.membership.manage`, `projects.access.manage` وصلاحيات وثائق/ingestion ضمن نطاق المشروع |
| `department_lead` | صلاحيات قسمية عبر `RoleAssignment(scope=department)` |
| `auditor_viewer` | صلاحيات القراءة فقط (`*.view`, `*.read`) |
| `service_orchestrator` | نقاط داخلية عبر bearer token فقط |

## جدول السياسة النهائي لنقاط النهاية (الأساسي)
| مجموعة المسارات | الطرق | الصلاحية المطلوبة | سياق النطاق | الأدوار المسموح لها |
|---|---|---|---|---|
| `/api/v1/schema/` | GET | authenticated | system | مستخدمون داخليون موثقون |
| `/api/v1/docs/` | GET | authenticated | system | مستخدمون داخليون موثقون |
| `/api/v1/users/auth/login` | POST | تسجيل دخول عام | لا يوجد | عام |
| `/api/v1/users/auth/refresh` | POST | refresh token صالح | لا يوجد | حامل التوكن |
| `/api/v1/users/auth/me` | GET | authenticated | المستخدم نفسه | جميع المستخدمين الموثقين |
| `/api/v1/users/auth/logout` | POST | authenticated | المستخدم نفسه | جميع المستخدمين الموثقين |
| `/api/v1/users/auth/logout-all` | POST | authenticated + تدوير توكن | المستخدم نفسه | جميع المستخدمين الموثقين |
| `/api/v1/departments/departments/*` | CRUD | `users.department.manage` | system | `system_admin` |
| `/api/v1/users/users/*` | CRUD | `users.manage` | قائمة مقيدة بالشركة لغير superuser | `system_admin` |
| `/api/v1/users/roles/*` | CRUD | `users.role.manage` | عام | `system_admin` |
| `/api/v1/users/user-project-roles/*` | CRUD | `users.project_role.manage` | project | `system_admin` |
| `/api/v1/users/permissions/*` | CRUD | `users.permission.manage` | عام | `system_admin` |
| `/api/v1/users/role-permissions/*` | CRUD | `users.permission.manage` | عام | `system_admin` |
| `/api/v1/users/role-assignments/*` | CRUD | `users.role.assign` | تحقق صارم لنطاق system/company/project/department | `system_admin` ومسؤول IAM مفوض |
| `/api/v1/users/direct-permission-grants/*` | CRUD | `users.permission.grant` | تحقق صارم للنطاق | `system_admin` ومسؤول IAM مفوض |
| `/api/v1/companies/companies/*` | CRUD | `companies.manage` | نطاق الشركة لغير superuser | `system_admin` و`company_admin` |
| `/api/v1/companies/company-memberships/*` | CRUD | `companies.membership.manage` | company | `company_admin` |
| `/api/v1/companies/certification-types/*` | CRUD | `companies.certification.manage` | إنشاء عام محصور بـ superuser | `system_admin`/مسؤول امتثال |
| `/api/v1/companies/company-certifications/*` | CRUD | `companies.certification.manage` | company | `company_admin`/مسؤول امتثال |
| `/api/v1/documents/*` | جذر مجموعة API (Router) | يرث من المسارات الفرعية أدناه | غير منطبق | غير منطبق |
| `/api/v1/projects/projects/*` | CRUD + أفعال الحالة | `projects.manage` | company | `company_admin`/`project_admin` |
| `/api/v1/projects/project-memberships/*` | CRUD | `projects.membership.manage` | project->company | `project_admin`/`company_admin` |
| `/api/v1/projects/project-company-access/*` | CRUD | `projects.access.manage` | project->company | `project_admin`/`company_admin` |
| `/api/v1/documents/categories/*` | CRUD | `documents.category.manage` | taxonomy عام (الإنشاء محصور بـ superuser) | `system_admin`/مسؤول محتوى مفوض |
| `/api/v1/documents/tags/*` | CRUD | `documents.tag.manage` | taxonomy عام (الإنشاء محصور بـ superuser) | `system_admin`/مسؤول محتوى مفوض |
| `/api/v1/documents/documents/*` | CRUD | `documents.manage` | company/project (قائمة مقيدة بالمستأجر) | أدوار المحتوى |
| `/api/v1/documents/document-versions/*` | CRUD | `documents.version.manage` | company/project (قائمة مقيدة بالمستأجر) | أدوار المحتوى |
| `/api/v1/documents/document-chunks/*` | CRUD | `documents.chunk.manage` | company/project (قائمة مقيدة بالمستأجر) | أدوار المحتوى |
| `/api/v1/ingestion/*` | متنوعة | صلاحيات `ingestion.*` بحسب المسار | company/project | أدوار ingestion |
| `/api/v1/ingestion/status/` | GET | `ingestion.status.read` | منصة (صحة عامة؛ غير مميزة بالمستأجر) | من يملك الصلاحية |
| `/api/v1/audit/status/` | GET | `audit.status.read` | منصة (صحة عامة؛ غير مميزة بالمستأجر) | أدوار التدقيق/الإدارة |
| `/api/v1/ai-config/orchestrator-bundle/*` | GET | internal bearer token | company id | `service_orchestrator` |
| `/api/v1/ai-config/telemetry*` | POST | internal bearer token | payload | `service_orchestrator` |
| `/api/v1/ai-config/token-version/*` | GET | internal bearer token | user id | `service_orchestrator` |

## قواعد المنع الافتراضي (Deny-Default)
- `HasCodePermission` يرفض الوصول عند غياب `permission_code`.
- أي endpoint يستخدم `HasCodePermission` يجب أن يحدد `permission_code` بشكل صريح.
- نقاط الـ API الداخلية مرفوضة بدون bearer token داخلي صحيح.

## ملاحظات حوكمة
- `ingestion/status` و`audit/status` **على مستوى المنصة**: RBAC يحدد من يستدعيها، لكن الاستجابة لا تُفلتر بـ `company_id` أو المشروع. أضف معاملات أو حمولات لكل مستأجر فقط عند وجود منطق صحة فعلي لكل مستأجر.
- يجب تطابق `scope` مع مفاتيح السياق في تعيين الدور/المنح المباشرة (مفعل بالتحقق).
- يجب الحفاظ على كتالوج الصلاحيات كاملا عبر migrations وأمر `check_permission_catalog`.
- لا تمنح صلاحيات system-level لأدوار tenant إلا بموافقة حوكمة رسمية.

