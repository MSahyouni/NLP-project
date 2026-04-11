# خطة تطوير الواجهة الأمامية OSINT
## Frontend Development Roadmap & Implementation Guide

---

## 📊 ملخص التطوير

| المرحلة | المدة | الخصائص | الحالة |
|-------|------|--------|------|
| **Foundation** | أسبوعان | Base components, State, API | Complete |
| **Core Dashboard** | مستمر | Active app router dashboard + map + incidents + live | In Progress |
| **Real-time** | أسبوع | WebSocket, Streaming | Planned |
| **Advanced** | أسبوعان | 15+ panels، Search | Planned |
| **Polish** | أسبوع | Optimization، Documentation | In Progress |

---

## Current Implemented Delta

تم تنفيذ العناصر التالية فعلياً في واجهة التشغيل الحالية داخل `apps/web/app` و`apps/web/components`:

- تحميل مرن للبيانات مع `Promise.allSettled`
- شريط حالة لمصادر البيانات مع زر تحديث فوري
- خريطة محسّنة مدمجة داخل لوحة النظرة العامة
- لوحة بث مباشر للقنوات
- شريط أحداث مباشر متحرك للحوادث
- لوحة تشغيل مصغرة لملخص المصادر والمخاطر
- فلاتر زمنية سريعة للحوادث (`15د`, `1س`, `6س`, `24س`)
- تحقق بناء إنتاجي ناجح عبر `npm run build`

### أقرب الخطوات التالية
```
[ ] Watchlist للحوادث المثبتة
[ ] Sector trend summary داخل لوحة الحوادث
[ ] Smart ticker prioritization للأحداث الحرجة
[ ] توسيع لوحات API المباشرة
```

---

## Phase 1: Foundation (الأساس) ⚡

### 1.1 إعداد الهيكل

**الملفات المطلوبة:**
```
src/types/
  ├── index.ts
  ├── panel.ts
  ├── data.ts
  ├── api.ts
  └── state.ts

src/lib/
  ├── state/
  │   ├── store.ts
  │   ├── panelSlice.ts
  │   ├── alertSlice.ts
  │   └── userSlice.ts
  │
  ├── api/
  │   ├── client.ts
  │   ├── endpoints.ts
  │   └── cache.ts
  │
  └── hooks/
      ├── usePanelData.ts
      ├── useWebSocket.ts
      └── useAlerts.ts

src/components/base/
  ├── Panel.tsx
  ├── Card.tsx
  ├── Badge.tsx
  └── Loading.tsx
```

**الخطوات:**
```typescript
// 1. Create types/panel.ts
export interface Panel {
  id: string;
  type: string;
  title: string;
  enabled: boolean;
  priority: number;
  refreshInterval: number;
}

export interface PanelData {
  id: string;
  data: any;
  loading: boolean;
  error: Error | null;
  lastUpdated: Date;
}

// 2. Create lib/state/store.ts with Zustand
import create from 'zustand';

interface AppState {
  panels: Record<string, PanelData>;
  setPanelData: (id, data) => void;
}

// 3. Create components/base/Panel.tsx
interface PanelProps {
  id: string;
  title: string;
  loading?: boolean;
  error?: Error | null;
  children: React.ReactNode;
}

export function Panel({ id, title, loading, error, children }: PanelProps) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h2>{title}</h2>
        {loading && <Spinner />}
      </div>
      <div className="panel-content">
        {error ? <Error error={error} /> : children}
      </div>
    </div>
  );
}
```

**الاختبارات:**
```
[ ] Panel component renders correctly
[ ] Loading state displays spinner
[ ] Error state shows error message
[ ] State management initializes
[ ] API client can make requests
```

---

### 1.2 إعداد الـ API Client

```typescript
// lib/api/client.ts

class APIClient {
  private baseUrl: string;
  private cache: Map<string, CacheEntry>;
  
  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
    this.cache = new Map();
  }
  
  async get<T>(endpoint: string, options?: RequestOptions): Promise<T> {
    const cacheKey = `GET:${endpoint}`;
    
    // Check cache
    const cached = this.cache.get(cacheKey);
    if (cached && !this.isExpired(cached)) {
      return cached.data as T;
    }
    
    // Fetch
    const response = await fetch(
      `${this.baseUrl}${endpoint}`,
      { ...options, method: 'GET' }
    );
    
    if (!response.ok) {
      throw new APIError(response.status, response.statusText);
    }
    
    const data = await response.json();
    
    // Cache
    this.cache.set(cacheKey, {
      data,
      timestamp: Date.now(),
      ttl: options?.cacheTtl || 5 * 60 * 1000
    });
    
    return data;
  }
  
  async post<T>(endpoint: string, body: any, options?: RequestOptions): Promise<T> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...options?.headers },
      body: JSON.stringify(body)
    });
    
    if (!response.ok) {
      throw new APIError(response.status, response.statusText);
    }
    
    return response.json();
  }
  
  invalidateCache(pattern: RegExp) {
    for (const key of this.cache.keys()) {
      if (pattern.test(key)) {
        this.cache.delete(key);
      }
    }
  }
}

export const apiClient = new APIClient(
  process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
);
```

**الاختبارات:**
```
[ ] GET request succeeds
[ ] POST request succeeds
[ ] Cache returns data immediately
[ ] Expired cache is refreshed
[ ] Error handling works
[ ] InvalidateCache removes correct entries
```

---

### 1.3 إعداد State Management

```typescript
// lib/state/store.ts

import create from 'zustand';

interface PanelState {
  data: any;
  loading: boolean;
  error: Error | null;
  lastUpdated: Date | null;
}

interface AppState {
  // Panels data
  panels: Record<string, PanelState>;
  
  // UI state
  selectedPanel: string | null;
  sidebarOpen: boolean;
  
  // Actions
  setPanelLoading: (panelId: string, loading: boolean) => void;
  setPanelData: (panelId: string, data: any) => void;
  setPanelError: (panelId: string, error: Error | null) => void;
  setSelectedPanel: (panelId: string | null) => void;
  toggleSidebar: () => void;
}

export const useStore = create<AppState>((set) => ({
  panels: {},
  selectedPanel: null,
  sidebarOpen: true,
  
  setPanelLoading: (panelId, loading) =>
    set(state => ({
      panels: {
        ...state.panels,
        [panelId]: { ...state.panels[panelId], loading }
      }
    })),
  
  setPanelData: (panelId, data) =>
    set(state => ({
      panels: {
        ...state.panels,
        [panelId]: {
          ...state.panels[panelId] || {},
          data,
          lastUpdated: new Date(),
          error: null
        }
      }
    })),
  
  setPanelError: (panelId, error) =>
    set(state => ({
      panels: {
        ...state.panels,
        [panelId]: { ...state.panels[panelId], error }
      }
    })),
  
  setSelectedPanel: (panelId) =>
    set({ selectedPanel: panelId }),
  
  toggleSidebar: () =>
    set(state => ({ sidebarOpen: !state.sidebarOpen }))
}));
```

**الاختبارات:**
```
[ ] Store initializes with correct defaults
[ ] setPanelLoading updates state
[ ] setPanelData updates state and timestamp
[ ] setPanelError updates state
[ ] setSelectedPanel updates state
[ ] toggleSidebar toggles state
[ ] Multiple panels can have different states
```

---

## Phase 2: Core Panels (اللوحات الأساسية) 🎨

### 2.1 إنشاء NewsPanel

```typescript
// components/panels/NewsPanel/index.tsx

interface NewsArticle {
  id: string;
  title: string;
  url: string;
  source: string;
  publishedAt: Date;
  sentiment: 'positive' | 'neutral' | 'negative';
}

interface NewsCluster {
  id: string;
  title: string;
  articles: NewsArticle[];
  count: number;
  latestDate: Date;
  topic: string;
  velocity: number; // Articles per hour
  trend: 'rising' | 'stable' | 'falling';
}

export function NewsPanel() {
  const { data: clusters, loading, error } = 
    usePanelData<NewsCluster[]>('news-panel');
  
  const [searchTerm, setSearchTerm] = useState('');
  const [sortBy, setSortBy] = useState<'date' | 'velocity' | 'count'>('date');
  
  const filteredAndSorted = useMemo(() => {
    if (!clusters) return [];
    
    return clusters
      .filter(c => c.title.toLowerCase().includes(searchTerm.toLowerCase()))
      .sort((a, b) => {
        switch (sortBy) {
          case 'velocity': return b.velocity - a.velocity;
          case 'count': return b.count - a.count;
          case 'date':
          default: return b.latestDate.getTime() - a.latestDate.getTime();
        }
      });
  }, [clusters, searchTerm, sortBy]);
  
  return (
    <Panel title="News" loading={loading} error={error}>
      <div className="space-y-4">
        {/* Controls */}
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="Search..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="flex-1 px-3 py-2 border rounded"
          />
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as any)}
            className="px-3 py-2 border rounded"
          >
            <option value="date">Latest</option>
            <option value="velocity">Hot</option>
            <option value="count">Most Articles</option>
          </select>
        </div>
        
        {/* Cluster List */}
        <div className="space-y-2">
          {filteredAndSorted.map(cluster => (
            <NewsClusterCard
              key={cluster.id}
              cluster={cluster}
              onViewDetails={() => {}}
            />
          ))}
        </div>
      </div>
    </Panel>
  );
}

// components/panels/NewsPanel/NewsClusterCard.tsx
function NewsClusterCard({ cluster, onViewDetails }: { 
  cluster: NewsCluster;
  onViewDetails: () => void;
}) {
  return (
    <div className="border rounded p-3 hover:bg-gray-50 cursor-pointer">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <h3 className="font-semibold">{cluster.title}</h3>
          <p className="text-sm text-gray-600">{cluster.topic}</p>
          <div className="flex gap-2 mt-2">
            <Badge>{cluster.count} articles</Badge>
            <Badge>{cluster.velocity.toFixed(1)}/hr</Badge>
            <Badge sentiment={cluster.sentiment}>{cluster.trend}</Badge>
          </div>
        </div>
        <div className="text-right">
          <p className="text-xs text-gray-500">
            {formatTime(cluster.latestDate)}
          </p>
          <button
            onClick={onViewDetails}
            className="text-blue-600 hover:underline text-sm mt-1"
          >
            Details →
          </button>
        </div>
      </div>
    </div>
  );
}
```

### 2.2 تحديث MapPanel

```typescript
// components/panels/MapPanel/index.tsx

import { EnhancedMap } from '@/components/enhanced-map';

interface MapPanelProps {
  incidents: Incident[];
  selectedIncident: Incident | null;
  onSelectIncident: (incident: Incident) => void;
}

export function MapPanel({
  incidents,
  selectedIncident,
  onSelectIncident
}: MapPanelProps) {
  const [viewRegion, setViewRegion] = useState<'global' | 'mena' | 'eastern' | 'eastern-europe'>('global');
  
  return (
    <Panel title="Global Map">
      <EnhancedMap
        incidents={incidents}
        selectedIncident={selectedIncident}
        onSelectIncident={onSelectIncident}
        defaultRegion={viewRegion}
      />
    </Panel>
  );
}
```

### 2.3 إنشاء InsightsPanel

```typescript
// components/panels/InsightsPanel/index.tsx

interface Insight {
  id: string;
  title: string;
  content: string; // AI-generated summary
  sources: string[];
  tags: string[];
  confidence: number; // 0-1
  createdAt: Date;
}

export function InsightsPanel() {
  const { data: insights, loading, error } = 
    usePanelData<Insight[]>('insights-panel', {
      refreshInterval: 10 * 60 * 1000 // 10 minutes
    });
  
  return (
    <Panel title="AI Insights" loading={loading} error={error}>
      <div className="space-y-3">
        {insights?.map(insight => (
          <InsightCard key={insight.id} insight={insight} />
        ))}
      </div>
    </Panel>
  );
}

function InsightCard({ insight }: { insight: Insight }) {
  return (
    <div className="border-l-4 border-blue-500 p-3 bg-blue-50 rounded">
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <h4 className="font-semibold text-sm">{insight.title}</h4>
          <p className="text-xs text-gray-600 mt-1">{insight.content}</p>
          <div className="flex gap-1 mt-2">
            {insight.tags.map(tag => (
              <Badge key={tag}>{tag}</Badge>
            ))}
          </div>
        </div>
        <div className="text-right">
          <div className="text-xs">
            {Math.round(insight.confidence * 100)}% confidence
          </div>
          <p className="text-xs text-gray-500 mt-1">
            {formatTime(insight.createdAt)}
          </p>
        </div>
      </div>
    </div>
  );
}
```

### 2.4 إنشاء AlertPanel

```typescript
// components/panels/AlertPanel/index.tsx

interface Alert {
  id: string;
  title: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  message: string;
  source: string;
  location?: string;
  createdAt: Date;
  acknowledged: boolean;
}

export function AlertPanel() {
  const { data: alerts, loading } = 
    usePanelData<Alert[]>('alerts-panel', {
      refreshInterval: 1 * 60 * 1000 // 1 minute
    });
  
  const [filter, setFilter] = useState<'all' | 'unacknowledged'>('unacknowledged');
  
  const filtered = alerts?.filter(a => {
    if (filter === 'unacknowledged') return !a.acknowledged;
    return true;
  }) || [];
  
  const bySeverity = Object.groupBy(filtered, a => a.severity);
  
  return (
    <Panel title="Alerts" loading={loading}>
      <div className="space-y-3">
        <div className="flex gap-2">
          <button
            onClick={() => setFilter('all')}
            className={`px-3 py-1 rounded text-sm ${
              filter === 'all' ? 'bg-blue-500 text-white' : 'border'
            }`}
          >
            All
          </button>
          <button
            onClick={() => setFilter('unacknowledged')}
            className={`px-3 py-1 rounded text-sm ${
              filter === 'unacknowledged' ? 'bg-blue-500 text-white' : 'border'
            }`}
          >
            Unacknowledged ({filtered.length})
          </button>
        </div>
        
        {Object.entries(bySeverity).map(([severity, alerts]) => (
          <div key={severity}>
            <h3 className="text-xs font-bold uppercase">{severity}</h3>
            {alerts?.map(alert => (
              <AlertCard key={alert.id} alert={alert} />
            ))}
          </div>
        ))}
      </div>
    </Panel>
  );
}
```

**الاختبارات:**
```
[ ] NewsPanel fetches and displays clusters
[ ] NewsPanel search filters results
[ ] NewsPanel sort order works
[ ] MapPanel renders enhanced map
[ ] InsightsPanel displays AI summaries
[ ] AlertPanel groups by severity
[ ] AlertPanel filter works
```

---

## Phase 3: Real-time Features (الميزات المباشرة) 🔴

### 3.1 WebSocket Integration

```typescript
// lib/websocket.ts

class WebSocketManager {
  private ws: WebSocket | null = null;
  private url: string;
  private listeners: Map<string, Set<Callback>>;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  
  constructor(url: string) {
    this.url = url;
    this.listeners = new Map();
  }
  
  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      try {
        this.ws = new WebSocket(this.url);
        
        this.ws.onopen = () => {
          console.log('WebSocket connected');
          this.reconnectAttempts = 0;
          resolve();
        };
        
        this.ws.onmessage = (event) => {
          const message = JSON.parse(event.data);
          const { channel, data } = message;
          
          if (this.listeners.has(channel)) {
            this.listeners.get(channel)!.forEach(callback => {
              callback(data);
            });
          }
        };
        
        this.ws.onerror = (event) => {
          console.error('WebSocket error:', event);
          reject(event);
        };
        
        this.ws.onclose = () => {
          console.log('WebSocket disconnected');
          this.attemptReconnect();
        };
      } catch (error) {
        reject(error);
      }
    });
  }
  
  subscribe(channel: string, callback: Callback): () => void {
    if (!this.listeners.has(channel)) {
      this.listeners.set(channel, new Set());
    }
    
    this.listeners.get(channel)!.add(callback);
    
    // Return unsubscribe function
    return () => {
      this.listeners.get(channel)?.delete(callback);
    };
  }
  
  send(channel: string, data: any) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ channel, data }));
    }
  }
  
  private attemptReconnect() {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
      console.log(`Reconnecting in ${delay}ms...`);
      
      setTimeout(() => {
        this.connect().catch(err => {
          console.error('Reconnection failed:', err);
        });
      }, delay);
    }
  }
  
  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

export const wsManager = new WebSocketManager(
  process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000/ws'
);
```

### 3.2 Hook للبيانات المباشرة

```typescript
// hooks/useRealtimePanel.ts

export function useRealtimePanel<T>(
  panelId: string,
  channel: string
): { data: T | null; loading: boolean; error: Error | null } {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  
  useEffect(() => {
    // Initial fetch
    apiClient.get<T>(`/panels/${panelId}`)
      .then(data => {
        setData(data);
        setLoading(false);
      })
      .catch(err => {
        setError(err);
        setLoading(false);
      });
    
    // Subscribe to updates
    const unsubscribe = wsManager.subscribe(channel, (newData: T) => {
      setData(newData);
    });
    
    return unsubscribe;
  }, [panelId, channel]);
  
  return { data, loading, error };
}
```

**الاختبارات:**
```
[ ] WebSocket connects successfully
[ ] Subscribe adds listener
[ ] Message triggers callback
[ ] Unsubscribe removes listener
[ ] Reconnection works
[ ] useRealtimePanel fetches initial data
[ ] useRealtimePanel receives updates
```

---

## Phase 4: Advanced Panels (اللوحات المتقدمة) 🚀

### 4.1 قائمة اللوحات المطلوبة

```typescript
// config/panels.ts

export const PANELS_CONFIG = {
  // Intelligence (3)
  'insights': {
    title: 'AI Insights',
    category: 'intelligence',
    priority: 1,
    refreshInterval: 600000,
    span: { width: 2, height: 2 }
  },
  'cii': {
    title: 'Country Instability Index',
    category: 'intelligence',
    priority: 2,
    refreshInterval: 300000,
    span: { width: 2, height: 2 }
  },
  'strategic-risk': {
    title: 'Strategic Risk',
    category: 'intelligence',
    priority: 3,
    refreshInterval: 600000,
    span: { width: 2, height: 2 }
  },
  
  // News (3)
  'news': {
    title: 'News',
    category: 'news',
    priority: 4,
    refreshInterval: 300000,
    span: { width: 2, height: 3 }
  },
  'live-news': {
    title: 'Live News',
    category: 'news',
    priority: 5,
    refreshInterval: 60000,
    span: { width: 2, height: 2 }
  },
  'trending': {
    title: 'Trending Topics',
    category: 'news',
    priority: 6,
    refreshInterval: 600000,
    span: { width: 1, height: 1 }
  },
  
  // Military (3)
  'military': {
    title: 'Military Movements',
    category: 'military',
    priority: 7,
    refreshInterval: 300000,
    span: { width: 2, height: 2 }
  },
  'cyber': {
    title: 'Cyber Threats',
    category: 'military',
    priority: 8,
    refreshInterval: 600000,
    span: { width: 2, height: 2 }
  },
  'sanctions': {
    title: 'Sanctions & Pressure',
    category: 'military',
    priority: 9,
    refreshInterval: 900000,
    span: { width: 1, height: 1 }
  },
  
  // ... Add more panels
};
```

### 4.2 Panel Registry Pattern

```typescript
// lib/panelRegistry.ts

class PanelRegistry {
  private panels: Map<string, any>;
  
  constructor() {
    this.panels = new Map();
  }
  
  register(id: string, component: React.ComponentType, config: PanelConfig) {
    this.panels.set(id, { component, config });
  }
  
  get(id: string) {
    return this.panels.get(id);
  }
  
  getAll() {
    return Array.from(this.panels.entries());
  }
}

export const panelRegistry = new PanelRegistry();

// Register all panels at app startup
panelRegistry.register('news', NewsPanel, PANELS_CONFIG['news']);
panelRegistry.register('map', MapPanel, PANELS_CONFIG['map']);
panelRegistry.register('insights', InsightsPanel, PANELS_CONFIG['insights']);
// ... etc
```

**الاختبارات:**
```
[ ] All panels registered
[ ] Get panel by ID works
[ ] Config loaded correctly
[ ] Component renders
```

---

## Phase 5: Polish & Performance (التحسينات) ✨

### 5.1 Optimization Strategies

```typescript
// utils/performance.ts

// 1. Memoization
export function useMemoMatrix<T>(data: T[], deps: any[]) {
  return useMemo(() => {
    console.time(`Transform data`);
    const result = processLargeDataset(data);
    console.timeEnd(`Transform data`);
    return result;
  }, deps);
}

// 2. Virtual Scrolling
export function VirtualPanelList({ 
  panels 
}: { 
  panels: PanelData[] 
}) {
  const { ref, size } = useVirtualizer({
    count: panels.length,
    size: 100,
    overscan: 5
  });
  
  return <div ref={ref} />;
}

// 3. Code Splitting
const NewsPanel = lazy(() => import('./panels/NewsPanel'));
const MapPanel = lazy(() => import('./panels/MapPanel'));

// 4. Image Optimization
// Use next/image for automatic optimization
```

### 5.2 Accessibility

```typescript
// components/base/Panel.tsx

export function Panel({ 
  id, 
  title, 
  loading, 
  error, 
  children 
}: PanelProps) {
  return (
    <section
      role="region"
      aria-label={title}
      aria-busy={loading}
      className="panel"
    >
      <header className="panel-header">
        <h2 id={`${id}-title`}>{title}</h2>
        {loading && <Spinner aria-hidden="true" />}
      </header>
      
      <main 
        className="panel-content"
        aria-describedby={error ? `${id}-error` : undefined}
      >
        {error ? (
          <div role="alert" id={`${id}-error`}>
            <Error error={error} />
          </div>
        ) : (
          children
        )}
      </main>
    </section>
  );
}
```

---

## 📋 Task Completion List

### Week 1-2: Foundation
```
[ ] Folder structure created
[ ] Types defined (Panel, PanelData, API)
[ ] Zustand store setup
[ ] API client created
[ ] Base Panel component
[ ] Unit tests for foundation
[ ] Documentation started
```

### Week 3-4: Core Panels
```
[ ] NewsPanel (with clustering, search, sort)
[ ] MapPanel (integrated EnhancedMap)
[ ] InsightsPanel (with API connection)
[ ] AlertPanel (real-time)
[ ] Status panel
[ ] Integration tests
[ ] StoryBook stories created
```

### Week 5: Real-time
```
[ ] WebSocket manager
[ ] useRealtimePanel hook
[ ] Alert streaming
[ ] Live news updates
[ ] Connection status indicator
[ ] Reconnection logic
[ ] E2E tests
```

### Week 6-7: Advanced Panels
```
[ ] Military panel
[ ] Infrastructure panel
[ ] Market panel
[ ] Climate panel
[ ] Strategic Risk panel
[ ] Advanced search
[ ] Advanced filtering
```

### Week 8: Polish
```
[ ] Dark mode
[ ] Accessibility audit
[ ] Performance optimization
[ ] Mobile responsive
[ ] Documentation complete
[ ] Deployment guide
[ ] User guide
```

---

## 🛠️ أدوات وتبعيات مقترحة

```json
{
  "dependencies": {
    "react": "^18.3",
    "next": "^15.5",
    "zustand": "^4.5",
    "@tanstack/react-query": "^5.0",
    "axios": "^1.7",
    "recharts": "^2.10",
    "d3": "^7.8",
    "lucide-react": "^0.263",
    "tailwindcss": "^3.4",
    "@tailwindcss/animate": "^1.0",
    "framer-motion": "^10.0",
    "zustand": "^4.5"
  },
  "devDependencies": {
    "@testing-library/react": "^14.0",
    "@testing-library/jest-dom": "^6.0",
    "jest": "^29.0",
    "@storybook/react": "^7.0",
    "typescript": "^5.0",
    "eslint": "^8.0"
  }
}
```

---

## 🎯 خطوات البداية الفورية

```bash
# 1. Create folder structure
mkdir -p apps/web/src/{types,lib,components,config,styles,tests}
mkdir -p apps/web/src/lib/{api,state,hooks}
mkdir -p apps/web/src/components/{base,layout,panels,charts,modals}

# 2. Create base files
touch apps/web/src/types/index.ts
touch apps/web/src/lib/state/store.ts
touch apps/web/src/lib/api/client.ts
touch apps/web/src/components/base/Panel.tsx

# 3. Install dependencies
cd apps/web
npm install zustand @tanstack/react-query axios recharts

# 4. Start development
npm run dev
```

---

