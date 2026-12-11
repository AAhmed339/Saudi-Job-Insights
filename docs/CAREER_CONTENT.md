# Career content: Saudi Job Insights (personal project)

## CV bullets (English)
- Built a Saudi labour-market BI platform from 22 quarterly GASTAT workbooks (2017–2026). The pipeline discovers and downloads new releases, parses tables by title, runs reconciliation checks and loads a SQLite star schema with 13 named SQL analyses (CTEs, window functions).
- Found and repaired two errors in a published official time series (a mislabelled quarter and a missing quarter) with automated, logged checks, so all totals reconcile across breakdowns.
- Delivered a bilingual (Arabic RTL / English) Streamlit app and a Power BI kit (40 DAX measures, Power Query). KPIs include Saudization, hiring rate, unemployment, wage gaps and regional concentration.
- Forecast Saudi employment with a rolling-origin backtest of 5 models (best MAPE 1.7%) and empirical intervals. Reported trend tests (Mann-Kendall, Theil-Sen) and effect sizes rather than p-values on full-count data.
- Built rule-based bilingual NLP for job ads (51 skills, 17 role families) and evaluated it honestly on a blind hand-labelled set (71% accuracy vs 15% baseline).

## نقاط السيرة الذاتية (عربي)
- بناء منصة ذكاء أعمال لسوق العمل السعودي من 22 ملفًا ربعيًا للهيئة العامة للإحصاء، تشمل اكتشاف الإصدارات الجديدة وتنزيلها، والتحقق من التطابق، ومخططًا نجميًا مع 13 تحليل SQL.
- اكتشاف خطأين في سلسلة زمنية رسمية منشورة وإصلاحهما بفحوص آلية موثقة.
- تطبيق Streamlit ثنائي اللغة، وحزمة Power BI بأربعين مقياس DAX.
- تنبؤ بالتوظيف باختبار رجعي لخمسة نماذج (أفضل متوسط خطأ 1.7%)، واختبارات اتجاه وأحجام أثر.
- معالجة لغة ثنائية اللغة لإعلانات الوظائف، مع تقييم صادق على عينة اختبار معزولة (دقة 71%).

## LinkedIn post (EN)
I built **Saudi Job Insights**, a personal BI project on official GASTAT labour-market statistics.

What I learned:
- **Official data still needs validation.** One quarter in a published time series was mislabelled, and another was missing. Reconciliation checks caught both.
- **Full counts are not samples.** I reported effect sizes and ratios, and kept significance tests for trends and samples.
- **State limits plainly.** My job-ads sample has no salary field, so I used survey wages instead of inventing a "salary disclosure" metric.

Women are now 40.6% of Saudi workers in the register, and Saudi unemployment fell to 6.5% in 2026Q2 (GASTAT, re-aggregated).

Code, SQL, the app and the Power BI kit are on GitHub.

## منشور لينكدإن (عربي)
أنهيت مشروعًا شخصيًا بعنوان **مؤشرات سوق العمل السعودي**، مبنيًا على إحصاءات الهيئة العامة للإحصاء.

أهم ما تعلمته:
- **البيانات الرسمية نفسها تحتاج إلى تحقق.** وجدت ربعًا مكتوبًا خطأً وربعًا مفقودًا في سلسلة منشورة، واكتشفتهما فحوص المطابقة.
- **البيانات الإدارية حصر كامل.** لذلك عرضت أحجام الأثر بدل قيم p.
- **الشفافية في الحدود.** المشروع يوضح بصراحة ما لا تستطيع البيانات قوله.

## Interview story (STAR)
- **Situation:** I wanted a reproducible, honest view of the Saudi labour market from official sources.
- **Task:** Automate collection, guarantee consistency, and serve analysts in both SQL and BI tools.
- **Action:**
  - parsed tables by title rather than sheet number;
  - built reconciliation checks that fail the build;
  - logged repairs;
  - designed a star schema;
  - compared forecast models with a backtest;
  - separated a blind test set for the NLP classifier.
- **Result:** All 22 quarters reconcile exactly. Two source errors were found and repaired. The forecast error is 1.7% MAPE. The bilingual app and the Power BI kit are documented, and a monthly refresh is in place.
