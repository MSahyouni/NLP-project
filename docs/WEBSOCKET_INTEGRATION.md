# WebSocket Integration Guide

**التاريخ:** 9 أبريل 2026  
**المرحلة:** Phase 3 - Real-time Updates  

---

## 🔌 WebSocket Implementation

تم تطبيق نظام WebSocket كامل للتحديثات المباشرة.

### الملفات الجديدة

```
apps/web/lib/
├── websocket-manager.ts          # WebSocket manager class
└── hooks/
    └── useWebSocket.ts            # React hooks for WebSocket

apps/web/components/
├── real-time-incidents-provider.tsx    # Provider component
└── real-time-status-indicator.tsx      # Status UI component
```

---

## 🏗️ البنية المعمارية

```
WebSocket Connection
    ↓
WebSocketManager (Singleton)
    ↓
├── useWebSocket Hook
├── useWebSocketChannel Hook
└── RealTimeIncidentsProvider
    ↓
    ├── RealTimeStatusIndicator
    └── UpdatedIncidents
```

---

## 📡 WebSocket Manager

### الميزات

```typescript
class WebSocketManager {
  // Connection management
  connect(): Promise<void>
  disconnect(): void
  isConnected(): boolean

  // Channel subscription
  subscribe<T>(channel, callback): () => void
  getLastData(channel): T | undefined

  // Message sending
  send(type, data): boolean

  // Event listeners
  onConnect(callback): () => void
  onDisconnect(callback): () => void
  onWebSocketError(callback): () => void
}
```

### القنوات المدعومة

```typescript
type WebSocketEventType = 
  | "incidents"      // حوادث جديدة
  | "events"         // أحداث فورية
  | "alerts"         // تنبيهات
  | "sources"        // حالة المصادر
  | "metrics"        // المقاييس المحدثة
  | "health"         // صحة النظام
```

### الاستخدام المباشر

```typescript
import { 
  initializeWebSocket, 
  getWebSocketManager 
} from '@/lib/websocket-manager';

// Initialize
const manager = initializeWebSocket('ws://api.example.com/ws');

// Connect
await manager.connect();

// Subscribe
const unsubscribe = manager.subscribe('incidents', (data) => {
  console.log('New incidents:', data);
});

// Send message
manager.send('incidents', { filter: 'critical' });

// Unsubscribe
unsubscribe();

// Disconnect
manager.disconnect();
```

---

## ⚛️ React Hooks

### useWebSocket

Hook رئيسي لإدارة الاتصال

```typescript
const {
  isConnected,       // الحالة الحالية
  isConnecting,      // جاري الاتصال
  error,            // الأخطاء
  connect,          // دالة الاتصال
  disconnect,       // دالة قطع الاتصال
  subscribe,        // الاشتراك بقناة
  send,            // إرسال رسالة
  getLastData      // آخر بيانات مستقبلة
} = useWebSocket({
  autoConnect: true,
  url: 'ws://...',
  onConnect: () => {},
  onDisconnect: () => {},
  onError: (error) => {}
});
```

### useWebSocketChannel

Hook متخصص للقنوات

```typescript
const { 
  data,        // آخر بيانات مستقبلة
  loading,     // جاري التحميل
  error        // الأخطاء
} = useWebSocketChannel<Incident[]>(
  'incidents',
  (newData) => {
    // معالجة البيانات
  },
  true         // enabled
);
```

---

## 🎨 المكونات

### RealTimeIncidentsProvider

مزود للتحديثات المباشرة

```typescript
<RealTimeIncidentsProvider
  onIncidentsUpdate={(incidents) => {
    console.log('Incidents updated:', incidents);
  }}
>
  {children}
</RealTimeIncidentsProvider>
```

### RealTimeStatusIndicator

مؤشر حالة الاتصال

```typescript
// مؤشر كامل
<RealTimeStatusIndicator 
  detailed={true}
  showLabel={true}
/>

// مؤشر بسيط
<RealtimeDot />
```

### useRealTimeIncidents

Hook مخصص للحوادث

```typescript
const { 
  incidents,     // قائمة الحوادث
  isLoading,     // جاري التحميل
  error,         // الأخطاء
  isConnected    // حالة الاتصال
} = useRealTimeIncidents(true);
```

---

## 🔄 Reconnection Logic

النظام يعيد محاولة الاتصال تلقائياً:

```
محاولة 1: بعد 3 ثواني
محاولة 2: بعد 6 ثواني
محاولة 3: بعد 12 ثانية
محاولة 4: بعد 24 ثانية
محاولة 5: بعد 48 ثانية
ثم: توقف
```

---

## 💓 Heartbeat

إرسال ping كل 30 ثانية للحفاظ على الاتصال

```typescript
// تلقائي - لا حاجة لتكوين
// يُرسل ping كل 30 ثانية
```

---

## 🚀 الاستخدام في المكونات

### مثال 1: استخدام Hook

```typescript
'use client';

import { useRealTimeIncidents } from '@/components/real-time-incidents-provider';

export function MyComponent() {
  const { incidents, isConnected } = useRealTimeIncidents();

  return (
    <div>
      <div>
        {isConnected ? '✓ نشط' : '✗ قطع'}
      </div>
      {incidents.map(inc => (
        <div key={inc.id}>{inc.title}</div>
      ))}
    </div>
  );
}
```

### مثال 2: استخدام useWebSocketChannel

```typescript
'use client';

import { useWebSocketChannel } from '@/lib/hooks/useWebSocket';

export function AlertsComponent() {
  const { data: alerts } = useWebSocketChannel(
    'alerts',
    (newAlerts) => {
      console.log('New alerts:', newAlerts);
    }
  );

  return (
    <div>
      {alerts?.map(alert => (
        <Alert key={alert.id} alert={alert} />
      ))}
    </div>
  );
}
```

### مثال 3: Subscription Manual

```typescript
'use client';

import { useEffect } from 'react';
import { useWebSocket } from '@/lib/hooks/useWebSocket';

export function HealthComponent() {
  const { subscribe } = useWebSocket();

  useEffect(() => {
    const unsubscribe = subscribe('health', (health) => {
      console.log('System health:', health);
    });

    return unsubscribe;
  }, [subscribe]);

  return <div>Monitoring...</div>;
}
```

---

## ⚙️ Configuration

### متغيرات البيئة

```env
# .env.local
NEXT_PUBLIC_WEBSOCKET_URL=ws://localhost:8000/ws
```

### في app.tsx أو layout.tsx

```typescript
'use client';

import { RealTimeIncidentsProvider } from '@/components/real-time-incidents-provider';

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        <RealTimeIncidentsProvider>
          {children}
        </RealTimeIncidentsProvider>
      </body>
    </html>
  );
}
```

---

## 🔒 الأمان

### التحقق من الاتصال

```typescript
// تحقق دائماً من حالة الاتصال
if (isConnected) {
  ws.send('incidents', data);
}
```

### معالجة الأخطاء

```typescript
const { error } = useWebSocket({
  onError: (error) => {
    console.error('WebSocket error:', error);
    // Alert user
  }
});
```

---

## 🧪 الاختبار

### اختبار الاتصال

```typescript
import { WebSocketManager } from '@/lib/websocket-manager';

const manager = new WebSocketManager('ws://localhost:8000/ws');

// Test connection
await manager.connect();
console.log('Connected:', manager.isConnected());

// Test subscription
manager.subscribe('incidents', (data) => {
  console.log('Received:', data);
});

// Test sending
manager.send('incidents', { test: true });

// Cleanup
manager.disconnect();
```

---

## 📊 Performance

### تحسينات الأداء

- ✅ Debouncing للرسائل المتكررة
- ✅ Batch updates عند الحاجة
- ✅ Memory cleanup على الـ unsubscribe
- ✅ Heartbeat للحفاظ على الاتصال

---

## 🐛 استكشاف الأخطاء

### مشكلة: الاتصال لا يعمل

**الحل:**
1. تحقق من URL الـ WebSocket
2. تأكد من أن الخادم يدعم WebSocket
3. افحص CORS في الخادم

### مشكلة: الرسائل لا تُستقبل

**الحل:**
1. تأكد من الاشتراك في القناة الصحيحة
2. تحقق من صيغة البيانات المرسلة
3. افحص الخادم للأخطاء

### مشكلة: استهلاك ذاكرة عالي

**الحل:**
1. تأكد من الـ unsubscribe عند إزالة المكون
2. تجنب الـ circular subscriptions
3. استخدم useMemo للـ callbacks

---

## 📈 الخطوات القادمة

- [ ] تطبيق عمليات بث مجموعية (batch)
- [ ] إضافة compression للبيانات
- [ ] دعم الـ binary messages
- [ ] تطبيق الـ server-side events
- [ ] إضافة الـ metrics و logging

---

**آخر تحديث:** 9 أبريل 2026  
**الإصدار:** 3.0.0-websocket
