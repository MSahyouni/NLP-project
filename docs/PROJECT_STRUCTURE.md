# 📋 Project Structure - هيكل المشروع

## 🎯 نظرة عامة

```
Basir-OSINT/
├── 📂 apps/
│   ├── 📂 api/                  # Backend (FastAPI)
│   │   └── ...existing...
│   │
│   └── 📂 web/                  # Frontend (Next.js)
│       ├── 📂 app/              ✅ Active App Router UI
│       ├── 📂 components/       ✅ Active dashboard components
│       ├── 📂 lib/              ✅ Active frontend data helpers
│       ├── package.json
│       └── ...config files...
│
├── 📂 docs/
│   ├── ACTIVE_DOCS_INDEX.md        ✅ Primary docs entrypoint
│   ├── FRONTEND_ROADMAP.md         ✅ Roadmap
│   ├── PHASE2_*.md                 ✅ Phase 2 docs
│   ├── PHASE3_*.md                 ✅ Phase 3 docs
│   ├── PHASE4_*.md                 ✅ Phase 4 docs
│   ├── PHASE5_*.md                 ✅ Phase 5 docs
│   ├── PHASE6_*.md                 ✅ Phase 6 options
│   ├── archive/                    ✅ Historical docs
│   └── ...existing...
│
├── 📂 scripts/
│   ├── start_local.ps1
│   ├── stop_local.ps1
│   └── ...existing...
└── ...project files...
```

---

## 📁 Frontend Directory Tree (Current)

```
apps/web/
│
├── 📂 app/
│   ├── layout.tsx                 ✅ Global layout + fonts
│   ├── globals.css               ✅ Active visual system + map/ticker animations
│   └── page.tsx                  ✅ Dashboard composition + resilient data loading
│
├── 📂 components/
│   ├── dashboard-overview-panel.tsx   ✅ Hero + map + selected incident
│   ├── dashboard-section-tabs.tsx     ✅ Section tabs with hash navigation
│   ├── dashboard-types.ts             ✅ Active dashboard types
│   ├── enhanced-map.tsx               ✅ Enhanced incident map
│   ├── incidents-panel.tsx            ✅ Incident cards + quick time filters
│   ├── live-channels-panel.tsx        ✅ Live channels wall
│   ├── live-event-ticker.tsx          ✅ New live horizontal incident ticker
│   ├── monitor-dashboard.tsx          ✅ Main dashboard orchestrator
│   └── ops-summary-panel.tsx          ✅ New mini operations summary cards
│
├── 📂 lib/
│   ├── api.ts                    ✅ Active fetch layer for dashboard data
│   ├── geo.ts                    ✅ Geographic projection helpers
│   └── map-advanced-features.ts  ✅ Advanced map utilities
```

---

## 📊 Active Dashboard Snapshot

```
Current app-router frontend includes:
├── Resilient dashboard data loading
├── Source health banner + manual refresh
├── Enhanced interactive map
├── Live channels section
├── Live event ticker
├── Mini ops summary panel
└── Incident filtering with quick time presets

Validation status:
├── `npm run build` ✅ ناجح
├── Lint/type-check ✅ ناجح
└── Static generation ✅ ناجح
```

---

## 🎯 Active Component Hierarchy

```
HomePage
├── Resilient data fetch layer (`app/page.tsx`)
├── MonitorDashboard
│   ├── Source health banner
│   ├── LiveEventTicker
│   ├── OpsSummaryPanel
│   ├── DashboardSectionTabs
│   ├── DashboardOverviewPanel
│   │   ├── Metric tiles
│   │   ├── EnhancedMap
│   │   ├── Selected incident summary
│   │   └── Risk matrix
│   ├── LiveChannelsPanel
│   └── IncidentsPanel
│       ├── Search
│       ├── Severity filter
│       ├── Quick time filters
│       └── Incident card grid
└── Hash navigation + section observer
```

---

## 🔄 Data Flow

```
1. `app/page.tsx` starts parallel fetches
   ↓
2. API results are normalized into incidents / risks / geoPoints / metrics
   ↓
3. `MonitorDashboard` distributes data to banner, ticker, overview, live, and incidents sections
   ↓
4. User interaction updates selected incident and visible section state locally
   ↓
5. Reload or server refresh pulls a fresh snapshot from API endpoints
```

---

## 🗂️ File Naming Conventions

```
Type Definitions:
- panel.ts       (Panel-related types)
- data.ts        (Data models)
- api.ts         (API types)
- state.ts       (State types)
- ui.ts          (UI types)

Components:
- PanelName.tsx  (React component)
- index.ts       (Barrel export)
- hooks.ts       (Component-specific hooks)

Utilities:
- functionName.ts (Utility functions)
- useName.ts      (Custom hooks)

Configuration:
- panels.ts      (Panel configuration)
- colors.ts      (Color palette)
- api.ts         (API configuration)
```

---

## 🚀 How to Use Each Part

### Active Dashboard Types
```typescript
import { Incident, Risk, MetricTile } from '@/components/dashboard-types';
```

### Active API Layer
```typescript
import { getApiHealth, getDocumentStats, getClusteredEvents } from '@/lib/api';

const health = await getApiHealth();
const stats = await getDocumentStats();
const events = await getClusteredEvents();
```

### Active Components
```typescript
import { MonitorDashboard } from '@/components/monitor-dashboard';
import { LiveEventTicker } from '@/components/live-event-ticker';
import { OpsSummaryPanel } from '@/components/ops-summary-panel';
```

---

## 📚 Documentation Files Location

```
docs/
├── ACTIVE_DOCS_INDEX.md           ← فهرس المستندات النشطة (ابدأ من هنا)
├── FRONTEND_ROADMAP.md            ← خطة التطوير
├── PHASE2_DEVELOPMENT.md          ← تفاصيل المرحلة الثانية
├── PHASE3_WEBSOCKET_COMPLETE.md   ← تفاصيل المرحلة الثالثة
├── PHASE4_DOCUMENTATION_INDEX.md  ← فهرس وثائق المرحلة الرابعة
├── PHASE5_INTEGRATION_GUIDE.md    ← تكامل المرحلة الخامسة
├── PHASE6_OPTIONS_AND_ROADMAP.md  ← خيارات المرحلة السادسة
└── archive/README.md              ← دليل أرشفة التوثيق
```

---

## 🎯 Next Steps

### Immediate (Today)
- [ ] Run `npm install`
- [ ] Run `npm run dev`
- [ ] Test components in browser

### Short Term (This Week)
- [ ] Read architecture.md
- [ ] Understand the structure
- [ ] Try creating a simple component

### Medium Term (Next Week)
- [ ] Start Phase 2 - Core Panels
- [ ] Implement InsightsPanel
- [ ] Integrate MapPanel
- [ ] Add search functionality

### Long Term (Next Months)
- [ ] Implement all 37 panels
- [ ] Real-time WebSocket
- [ ] LLM integration
- [ ] Production deployment

---

## ✅ Ready to Go?

Your foundation is complete! ✨

**Next command:**
```bash
cd apps/web
npm run dev
```

**Then open:** http://localhost:3000

---

**Happy coding! 🚀**
