import { useMutation, useQuery } from '@tanstack/react-query'

import { api } from '../lib/api'

/** Run gap analysis for a stored resume against a target role. */
export function useAnalyzeGaps() {
  return useMutation({
    mutationFn: ({ resumeId, targetRole }: { resumeId: string; targetRole: string }) =>
      api.analyzeGaps(resumeId, targetRole),
  })
}

/** Fetch a previously computed gap report by id. */
export function useGapReport(reportId?: string) {
  return useQuery({
    queryKey: ['gap-report', reportId],
    queryFn: () => api.getGapReport(reportId as string),
    enabled: Boolean(reportId),
  })
}

/** Fetch corpus-wide topic + trending-skill stats for the dashboard. */
export function useCorpusStats() {
  return useQuery({
    queryKey: ['corpus-stats'],
    queryFn: () => api.corpusStats(),
    staleTime: 60_000,
  })
}
