# Phase 4 Integration Guide - Adding Search to Monitor Dashboard

**Purpose**: Step-by-step guide to integrate global search into `monitor-dashboard.tsx`  
**Difficulty**: Easy (15 minutes)

---

## Step 1: Import Required Components

Add these imports to `monitor-dashboard.tsx`:

```typescript
import { SearchModal } from "@/components/search-modal";
import { SearchKeyboardIndicator } from "@/components/search-keyboard-indicator";
import { SearchResult } from "@/lib/search/search-engine";
import { useGlobalSearchShortcut } from "@/lib/hooks/useGlobalSearchShortcut";
```

---

## Step 2: Add State Management

Inside the component function:

```typescript
export function MonitorDashboard(props) {
  const { isSearchModalOpen, setIsSearchModalOpen } = useGlobalSearchShortcut();
  const [selectedSearchResult, setSelectedSearchResult] =
    useState<SearchResult | null>(null);

  // ... rest of component
}
```

---

## Step 3: Add Search Callback Handler

```typescript
const handleSearchResultSelect = (result: SearchResult) => {
  setSelectedSearchResult(result);

  // Handle different result types
  if (result.type === "incident") {
    // Highlight incident in IncidentsPanel
    const incident = props.manager.incidents.find(i => i.id === result.id);
    if (incident) {
      // TODO: Scroll to incident or open detail view
      console.log("Selected incident:", incident);
    }
  } else if (result.type === "location") {
    // TODO: Pan map to location
    console.log("Selected location:", result.metadata.location);
  } else if (result.type === "sector") {
    // TODO: Highlight sector in trends
    console.log("Selected sector:", result.title);
  }

  // Auto-close modal after selection
  setIsSearchModalOpen(false);
};
```

---

## Step 4: Add Search Keyboard Indicator to Header

In the dashboard header/title section:

```typescript
return (
  <div className="space-y-4">
    {/* Header with search indicator */}
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-3">
        <RealTimeStatusIndicator />
        <h1 className="text-2xl font-bold text-[#1f1f1f]">
          لوحة التحكم الحية
        </h1>
      </div>
      <SearchKeyboardIndicator
        onClick={() => setIsSearchModalOpen(true)}
      />
    </div>

    {/* ... rest of dashboard */}
  </div>
);
```

---

## Step 5: Add Search Modal Component

At the end of the return JSX (before closing brace):

```typescript
return (
  <div>
    {/* ... dashboard content ... */}

    {/* Add search modal at the end */}
    <SearchModal
      incidents={props.manager.incidents}
      isOpen={isSearchModalOpen}
      onClose={() => setIsSearchModalOpen(false)}
      onSelectResult={handleSearchResultSelect}
    />
  </div>
);
```

---

## Complete Integration Example

Here's a complete updated `monitor-dashboard.tsx` excerpt:

```typescript
"use client";

import React, { useState } from "react";
import { RealTimeStatusIndicator } from "@/components/real-time-status-indicator";
import { SearchModal } from "@/components/search-modal";
import { SearchKeyboardIndicator } from "@/components/search-keyboard-indicator";
import { SearchResult } from "@/lib/search/search-engine";
import { useGlobalSearchShortcut } from "@/lib/hooks/useGlobalSearchShortcut";
import { IncidentsPanel } from "@/components/incidents-panel";
import { WatchlistPanel } from "@/components/watchlist-panel";
import { SectorTrendsPanel } from "@/components/sector-trends-panel";
import { ExtendedApiPanel } from "@/components/extended-api-panel";
import { LiveEventTicker } from "@/components/live-event-ticker";

export function MonitorDashboard(props: {
  manager: ManagerData;
  stats: StatsData;
}) {
  const { isSearchModalOpen, setIsSearchModalOpen } = useGlobalSearchShortcut();
  const [selectedSearchResult, setSelectedSearchResult] =
    useState<SearchResult | null>(null);

  const handleSearchResultSelect = (result: SearchResult) => {
    setSelectedSearchResult(result);

    // Route based on result type
    switch (result.type) {
      case "incident": {
        const incident = props.manager.incidents.find(i => i.id === result.id);
        if (incident) {
          // TODO: Highlight in IncidentsPanel or navigate
          console.log("Selected incident:", incident);
          // You could:
          // - Scroll IncidentsPanel to this incident
          // - Open incident detail modal
          // - Highlight row with animation
        }
        break;
      }
      case "event": {
        console.log("Selected event:", result.title);
        // TODO: Handle event selection
        break;
      }
      case "location": {
        console.log("Selected location:", result.metadata.location);
        // TODO: Pan map to location, highlight incidents in region
        break;
      }
      case "sector": {
        console.log("Selected sector:", result.title);
        // TODO: Highlight in SectorTrendsPanel
        break;
      }
    }

    // Close modal after 200ms (allowing for highlight animation)
    setTimeout(() => {
      setIsSearchModalOpen(false);
    }, 200);
  };

  return (
    <div className="space-y-4">
      {/* Header with Search Indicator */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-[#e3ddcf]">
        <div className="flex items-center gap-3">
          <RealTimeStatusIndicator />
          <h1 className="text-2xl font-bold text-[#1f1f1f]">
            لوحة التحكم الحية
          </h1>
        </div>
        <div className="flex items-center gap-4">
          {/* Search indicator button */}
          <SearchKeyboardIndicator
            onClick={() => setIsSearchModalOpen(true)}
          />
        </div>
      </div>

      {/* Show selected result indicator */}
      {selectedSearchResult && (
        <div className="mx-4 p-3 bg-[#d4ccb8]/20 border border-[#d4ccb8] rounded-lg text-sm text-[#1f1f1f]">
          Selected: <strong>{selectedSearchResult.title}</strong>
        </div>
      )}

      {/* Main dashboard grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 px-4">
        {/* Left column */}
        <div className="lg:col-span-2 space-y-4">
          <IncidentsPanel
            incidents={props.manager.incidents}
            highlighted={selectedSearchResult?.id}
          />
          <LiveEventTicker incidents={props.manager.incidents} />
        </div>

        {/* Right column */}
        <div className="space-y-4">
          <WatchlistPanel incidents={props.manager.incidents} />
          <SectorTrendsPanel incidents={props.manager.incidents} />
        </div>
      </div>

      {/* Full-width panels */}
      <div className="px-4 space-y-4">
        <ExtendedApiPanel
          manager={props.manager}
          stats={props.stats}
        />
      </div>

      {/* Search Modal */}
      <SearchModal
        incidents={props.manager.incidents}
        isOpen={isSearchModalOpen}
        onClose={() => setIsSearchModalOpen(false)}
        onSelectResult={handleSearchResultSelect}
      />
    </div>
  );
}
```

---

## Step 6: Add Highlighting to IncidentsPanel (Optional)

If you want to highlight selected search results:

```typescript
interface IncidentsPanelProps {
  incidents: Incident[];
  highlighted?: string; // Incident ID to highlight
}

export function IncidentsPanel({ incidents, highlighted }: IncidentsPanelProps) {
  return (
    <div>
      {incidents.map((incident) => (
        <div
          key={incident.id}
          className={`
            incident-row p-3 rounded border
            ${highlighted === incident.id
              ? "bg-yellow-100 border-yellow-400 shadow-lg"
              : "bg-white border-[#e3ddcf]"
            }
          `}
        >
          {/* Incident content */}
        </div>
      ))}
    </div>
  );
}
```

---

## Testing the Integration

After implementation, test these scenarios:

### 1. Search Modal Opens
```
✅ Press Cmd+K (Mac) or Ctrl+K (Windows)
✅ Search modal appears
✅ Input field is focused
```

### 2. Search and Select
```
✅ Type incident name in search
✅ Results appear in groups
✅ Click a result
✅ Modal closes
✅ Dashboard updates (if highlighting implemented)
```

### 3. Keyboard Interaction
```
✅ Escape key closes modal
✅ Clicking outside closes modal
✅ Clear button (X) clears search
```

---

## Advanced: Add Navigation to Detail View

For incident details, you might add:

```typescript
const handleSearchResultSelect = (result: SearchResult) => {
  if (result.type === "incident") {
    // Navigate to incident detail page
    router.push(`/incidents/${result.id}`);
  } else if (result.type === "location") {
    // Navigate to location view
    router.push(`/map?location=${encodeURIComponent(result.metadata.location || '')}`);
  }
};
```

---

## Advanced: Add Search History

To persist recent searches:

```typescript
const [searchHistory, setSearchHistory] = useState<SearchResult[]>([]);

const handleSearchResultSelect = (result: SearchResult) => {
  // Add to history
  setSearchHistory(prev =>
    [result, ...prev.filter(r => r.id !== result.id)].slice(0, 10)
  );

  // Save to localStorage
  localStorage.setItem('search-history', JSON.stringify(searchHistory));

  // ... rest of handler
};
```

---

## Deployment Checklist

Before merging to main:

- [ ] Import statements added
- [ ] useGlobalSearchShortcut hook initialized
- [ ] SearchModal component added to JSX
- [ ] SearchKeyboardIndicator added to header
- [ ] Result selection handler implemented
- [ ] Tested Cmd+K / Ctrl+K opening
- [ ] Tested result selection
- [ ] Tested Escape key closing
- [ ] Tested clicking outside to close
- [ ] Verified no build errors
- [ ] Verified TypeScript types
- [ ] Tested on mobile
- [ ] Accessibility check (keyboard navigation)

---

## Common Issues & Solutions

### Issue: Modal doesn't appear
```typescript
// Ensure SearchModal is at top level of return JSX
// Check z-index (should be z-50 in component)
```

### Issue: Search not finding results
```typescript
// Verify incidents data is being passed correctly
console.log("Incidents count:", props.manager.incidents.length);
```

### Issue: Result selection not working
```typescript
// Check onSelectResult callback is wired
// Verify result.type matches expected types
```

### Issue: Keyboard shortcut not responsive
```typescript
// Ensure modal is in document (not hidden by display:none)
// Check browser console for errors
```

---

## File Locations

After integration:

```
apps/web/
├── components/
│   ├── monitor-dashboard.tsx ................. MODIFIED (add search)
│   ├── search-modal.tsx ...................... Already created
│   ├── search-keyboard-indicator.tsx ......... Already created
│   └── incidents-panel.tsx ................... Optional: add highlighting
├── lib/
│   ├── search/search-engine.ts ............... Already created
│   └── hooks/
│       ├── useSearch.ts ...................... Already created
│       └── useGlobalSearchShortcut.ts ........ Already created
└── docs/
    ├── PHASE4_QUICK_START.md ................. Reference
    └── PHASE4_INTEGRATION_GUIDE.md ........... This file
```

---

## Success Indicators

After integration, you should see:

✅ Search indicator in dashboard header  
✅ Search modal opens with Cmd+K  
✅ Results appear as you type  
✅ Results grouped by type  
✅ Relevance scores displayed  
✅ Result selection updates dashboard  
✅ No console errors  
✅ Performance remains smooth (< 100ms response)

---

## Next Steps

- [ ] Complete Phase 4 integration (this guide)
- [ ] Test thoroughly in development
- [ ] Deploy to staging
- [ ] Gather user feedback
- [ ] Proceed to Phase 5: Advanced Filters

**Ready?** Implement the integration steps above, then run `npm run build` to verify!

---

## Support

Questions or issues? Refer to:
- `/docs/PHASE4_QUICK_START.md` - Quick reference
- `/docs/PHASE4_GLOBAL_SEARCH_COMPLETE.md` - Full documentation
- Search component source code for examples

---

**Status**: Phase 4 Integration Guide Complete ✅
