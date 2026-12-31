import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { DEMO_REPORTS } from '../data/demoReports.js'

const DemoReportContext = createContext(null)
const HISTORY_STORAGE_KEY = 'installjail.analysis-history.v1'

function readHistory() {
  if (typeof window === 'undefined') return []
  try {
    const parsed = JSON.parse(window.localStorage.getItem(HISTORY_STORAGE_KEY) || '[]')
    return Array.isArray(parsed) ? parsed.filter((entry) => entry?.id && entry?.report?.package) : []
  } catch {
    return []
  }
}

export function DemoReportProvider({ children }) {
  const [selectedId, setSelectedId] = useState(DEMO_REPORTS[0].id)
  const [historyEntries, setHistoryEntries] = useState(readHistory)

  function saveCurrentReport() {
    const report = DEMO_REPORTS.find((item) => item.id === selectedId)
    if (!report) return null
    const entry = {
      id: `local-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      source: 'user-saved-demonstration-prototype',
      savedAt: new Date().toISOString(),
      report: JSON.parse(JSON.stringify(report)),
    }
    setHistoryEntries((current) => [entry, ...current])
    return entry
  }

  function removeHistoryEntry(entryId) {
    setHistoryEntries((current) => current.filter((entry) => entry.id !== entryId))
    if (selectedId === entryId) setSelectedId(DEMO_REPORTS[0].id)
  }

  const savedEntry = historyEntries.find((entry) => entry.id === selectedId) || null
  const report = DEMO_REPORTS.find((item) => item.id === selectedId) || savedEntry?.report || null

  const value = useMemo(() => ({
    selectedId,
    setSelectedId,
    report,
    historyEntries,
    saveCurrentReport,
    removeHistoryEntry,
    currentReportIsSaved: Boolean(savedEntry),
    isLoadingPreview: selectedId === 'loading-preview',
    isEmptyPreview: selectedId === 'empty-preview',
    isFailedPreview: selectedId === 'failed-preview',
  }), [selectedId, report, historyEntries, savedEntry])

  useEffect(() => {
    if (typeof window === 'undefined') return
    try {
      window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(historyEntries))
    } catch {
      // The in-memory history remains usable when browser storage is unavailable.
    }
  }, [historyEntries])

  return <DemoReportContext.Provider value={value}>{children}</DemoReportContext.Provider>
}

export function useDemoReport() {
  const context = useContext(DemoReportContext)
  if (!context) throw new Error('useDemoReport must be used inside DemoReportProvider.')
  return context
}
