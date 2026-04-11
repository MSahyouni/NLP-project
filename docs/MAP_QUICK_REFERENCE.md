# دليل سريع لاستخدام الخريطة المحسّنة

## 🚀 البدء السريع

### استيراد المكون
```typescript
import { EnhancedMap } from "@/components/enhanced-map";
```

### الاستخدام الأساسي
```tsx
<EnhancedMap
  projectedPoints={points}
  selectedIncident={incident}
  selectedGeoPoints={selectedPoints}
  onSelectIncident={handleSelect}
  generatedAtLabel="2024-04-09 14:30"
/>
```

### أنواع البيانات المطلوبة
```typescript
interface GeoIncidentPoint {
  id: string;
  title: string;
  label: string;
  severity: "حرج" | "مرتفع" | "متوسط";
  lat: number;
  lng: number;
  incidentId?: string;
  x: number;  // إحداثي X المسقط (0-800)
  y: number;  // إحداثي Y المسقط (0-360)
}

interface Incident {
  id: string;
  title: string;
  sector: string;
  location: string;
  severity: "حرج" | "مرتفع" | "متوسط";
  time: string;
}
```

---

## 🎮 التحكم بالخريطة

### عناصر التحكم الموجودة:

| التحكم | الوظيفة | الموقع |
|--------|--------|--------|
| ▲ | تكبير (+0.3x) | يمين أعلى |
| ▼ | تصغير (-0.3x) | يمين أعلى |
| ⌂ | إعادة تعيين | يمين أعلى |
| [عالي/متوسط/منخفض] | مستوى التجميع | يمين أعلى |
| [🌡️] | تفعيل خريطة الحرارة | يمين أعلى |
| [المنطقة ▼] | اختيار المنطقة الإقليمية | يسار أسفل |
| [وسيلة إيضاحية] | عرض مستويات الحدة | يسار أسفل |

---

## 🎨 الألوان والحدات

### الحدات والألوان
```javascript
const SEVERITY_COLORS = {
  "حرج": {
    fill: "#6b1f2a",      // اللون الأساسي
    glow: "#a83a50",      // التوهج
    light: "#4a151e"      // النسخة الفاتحة
  },
  "مرتفع": {
    fill: "#054239",
    glow: "#0a6b57",
    light: "#032c22"
  },
  "متوسط": {
    fill: "#b9a779",
    glow: "#d4c4a0",
    light: "#8d7a4b"
  }
};
```

### أحجام النقاط
```
حرج:    16px (الأكبر)
مرتفع:  12px (متوسط)
متوسط:  9px  (الأصغر)
```

---

## ⚙️ الخيارات المتقدمة

### مستويات التجميع
```javascript
// عالي: يجمع النقاط القريبة جداً (radius: 25px)
// متوسط: تجميع معتدل (radius: 40px)  ← الافتراضي
// منخفض: تجميع أقل (radius: 60px)
```

### نطاقات الزوم
```javascript
// الحد الأدنى: 0.8x (تصغير)
// الحد الأقصى: 4x (تكبير)
// القيمة الافتراضية: 1x (عادي)
```

### المناطق الإقليمية
```javascript
{
  global:   { zoom: 1.0,  تجاه: (0, 0) },
  mena:     { zoom: 2.5,  تجاه: عرب الشرق الأوسط },
  africa:   { zoom: 2.2,  تجاه: أفريقيا },
  asia:     { zoom: 2.0,  تجاه: آسيا },
  europe:   { zoom: 2.3,  تجاه: أوروبا }
}
```

---

## 📊 الميزات المتقدمة

### استخدام مكتبة الأدوات
```typescript
import {
  clusterPoints,
  generateHeatmapLayer,
  calculateFitZoom,
  MapPerformanceMonitor
} from "@/lib/map-advanced-features";

// مثال 1: تجميع يدوي
const clusters = clusterPoints(myPoints, {
  radius: 40,
  maxZoom: 3,
  minZoom: 1
});

// مثال 2: توليد حرارة مخصصة
const heatmap = generateHeatmapLayer(myPoints, {
  intensity: 0.9,
  radiusMultiplier: 2,
  decayRate: 0.6
});

// مثال 3: حساب الزوم الأمثل
const { zoom, pan } = calculateFitZoom(
  myPoints,
  containerWidth,
  containerHeight,
  100 // padding
);

// مثال 4: مراقبة الأداء
const monitor = new MapPerformanceMonitor();
const fps = monitor.update();
console.log(`FPS: ${fps}, الأداء جيدة: ${monitor.isPerforming()}`);
```

---

## 🎬 الرسوم المتحركة

### الرسوم المتحركة المدمجة
```css
/* نبض النقاط */
animation: map-pulse 2s ease-in-out infinite;

/* التوهج */
animation: map-glow 2.5s ease-in-out infinite;

/* ظهور الشارات */
animation: cluster-badge-pop 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);

/* ظهور الحرارة */
animation: heat-layer-fade 0.6s ease-out forwards;
```

### إضافة رسوم متحركة مخصصة
```css
.my-custom-animation {
  animation: my-keyframes 1s ease-in-out infinite;
}

@keyframes my-keyframes {
  0% { opacity: 0.5; }
  50% { opacity: 1; }
  100% { opacity: 0.5; }
}
```

---

## 🔍 استكشاف الأخطاء

### المشكلة: النقاط غير مرئية
```
✓ تحقق من أن إحداثيات x, y موجودة
✓ تأكد من أن x في النطاق 0-800
✓ تأكد من أن y في النطاق 0-360
✓ حاول إعادة تعيين الخريطة (⌂)
```

### المشكلة: الخريطة بطيئة
```
✓ قلل عدد النقاط (> 1000 قد تسبب تأخير)
✓ استخدم التجميع "عالي"
✓ قلل مستوى التكبير
✓ قم بإيقاف خريطة الحرارة
```

### المشكلة: الألوان غير صحيحة
```
✓ تحقق من قيم الحدة (حرج/مرتفع/متوسط فقط)
✓ أعد تحميل الصفحة
✓ تحقق من ملف CSS
```

---

## 📱 التوافق الجوال

### الاستجابة
```
✓ جميع الأزرار قابلة للنقر على الهاتف
✓ الخريطة تتناسب مع حجم الشاشة
✓ التسميات تختفي عند الزوم المنخفض
✓ اللمس يعمل مثل الماوس
```

### النصائح للهاتف
```
• استخدم التجميع "منخفض" لتقليل الفوضى
• ابدأ بمنطقة إقليمية بدلاً من العالمية
• الزم ببطء باستخدام + و -
```

---

## 💡 أفضل الممارسات

### عند استخدام الخريطة:
```
✓ تحديث البيانات كل 30-60 ثانية
✓ التعامل مع حالات البيانات الفارغة
✓ عرض رسالة تحميل أثناء الحصول على البيانات
✓ اختبار على أجهزة مختلفة
✓ مراقبة الأداء بانتظام
```

### عند التخصيص:
```
✓ استخدم متغيرات CSS للألوان
✓ اختبر الرسوم المتحركة على أجهزة بطيئة
✓ وفر fallbacks للمتصفحات القديمة
✓ وثق أي تغييرات تجريها
```

---

## 🔧 التوسعات المقترحة

### إضافة ميزة: تصفية حسب الحدة
```typescript
const [filterSeverity, setFilterSeverity] = useState<string | null>(null);

const filteredPoints = useMemo(() => {
  if (!filterSeverity) return projectedPoints;
  return projectedPoints.filter(p => p.severity === filterSeverity);
}, [projectedPoints, filterSeverity]);

// استخدم filteredPoints في المكون
```

### إضافة ميزة: تصدير الخريطة
```typescript
const exportAsImage = () => {
  const canvas = document.createElement('canvas');
  const svg = svgRef.current;
  // ... تحويل SVG إلى صورة
};
```

### إضافة ميزة: المشاركة
```typescript
const shareMapView = () => {
  const url = `${window.location.origin}?map=view&zoom=${zoom}&region=${view}`;
  navigator.share({ title: 'Map', url });
};
```

---

## 📞 الموارد الإضافية

### الملفات ذات الصلة
- `apps/web/components/enhanced-map.tsx` - المكون الرئيسي
- `apps/web/lib/map-advanced-features.ts` - الأدوات المتقدمة
- `apps/web/app/globals.css` - الرسوم المتحركة والأنماط
- `docs/MAP_IMPROVEMENTS.md` - الوثائق الشاملة

### المراجع الخارجية
- [World Monitor](https://github.com/koala73/worldmonitor)
- [D3.js Documentation](https://d3js.org/)
- [SVG Specification](https://www.w3.org/TR/SVG/)

---

**آخر تحديث:** 2024-04-09
**الإصدار:** 1.0.0
