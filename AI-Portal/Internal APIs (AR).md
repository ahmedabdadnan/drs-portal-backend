# الواجهات الداخلية (AR)

## الهدف
نقاط الـ API الداخلية الخاصة بالـ orchestrator تعمل خدمة-إلى-خدمة ولا تستخدم JWT الخاص بالمستخدم النهائي.

## آلية المصادقة
- الكلاس: `InternalServiceTokenAuthentication`
- الهيدر: `Authorization: Bearer <token>`
- مصادر التوكن المقبولة:
  - `ORCHESTRATOR_INTERNAL_TOKENS` (قائمة مفصولة بفواصل)
  - `ORCHESTRATOR_INTERNAL_TOKEN` (توافق قديم)
- المقارنة تتم بأسلوب ثابت الزمن لتقليل مخاطر التسريب.
- `ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH` (افتراضي `12`، ضع `0` للتعطيل): يرفض أسرار أقصر من هذا الطول لتقليل استخدام توكنات ثابتة ضعيفة في الإنتاج.
- تُسجَّل محاولات المصادقة الفاشلة بمستوى **WARNING** مع حقول منظمة (`reason`، `path`، `remote_addr`، و`forwarded_for` اختياري). **لا** تُسجَّل قيمة التوكن الخام أو هيدر Authorization.
- يُعرَّف `authenticate_header` ليعيد DRF استجابة **401 Unauthorized** (مع `WWW-Authenticate: Bearer realm="orchestrator-internal"`) عند الفشل؛ بدونه يعيد DRF **403** لطلبات غير موثقة.

## نقاط النهاية
| المسار | الطريقة | الوظيفة | المستهلك |
|---|---|---|---|
| `/api/v1/ai-config/orchestrator-bundle/<company_id>/` | GET | جلب حزمة الإعدادات/النماذج/الوكلاء | خدمة Orchestrator |
| `/api/v1/ai-config/telemetry/` | POST | إرسال telemetry مفرد | خدمة Orchestrator |
| `/api/v1/ai-config/telemetry/batch/` | POST | إرسال telemetry على دفعات | خدمة Orchestrator |
| `/api/v1/ai-config/token-version/<user_id>/` | GET | التحقق من نسخة توكن المستخدم | خدمة Orchestrator |

## سياسة الوصول
- الوصول محصور بخدمات داخلية موثوقة تحمل bearer token صحيح.
- لا يستخدم من المتصفح أو العملاء الخارجيين.
- يجب تدوير التوكن بشكل دوري.

## تحديد المعدل على مستوى التطبيق (DRF)
- جميع مسارات `ai-config` الداخلية تستخدم `InternalAiConfigThrottle` (حسب IP المتصل؛ لا يوجد مستخدم مرتبط بهذه الـ views).
- الإعداد عبر `INTERNAL_AI_CONFIG_THROTTLE_RATE` (افتراضي `3000/min`). القيم `0` أو `off` أو `none` أو فارغة تعطل الـ throttling في ذلك البيئة.

## قائمة التقوية
- فصل أسرار التوكن الداخلي عن أسرار JWT الخاصة بالمستخدمين.
- تدوير التوكن مع نافذة تداخل (`ORCHESTRATOR_INTERNAL_TOKENS`).
- تفعيل rate limit على مستوى الشبكة/البوابة (يُكمّل throttling الـ DRF أعلاه).
- حصر المسارات على شبكة داخلية فقط.
- تسجيل حالات فشل المصادقة وتحليلها (مطبق في `InternalServiceTokenAuthentication`).

