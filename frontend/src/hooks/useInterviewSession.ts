import { useMutation, useQuery } from '@tanstack/react-query'

import { api } from '../lib/api'

/** Start an interview session; returns session id + first question. */
export function useStartInterview() {
  return useMutation({
    mutationFn: ({ resumeId, gapReportId }: { resumeId: string; gapReportId: string }) =>
      api.startInterview(resumeId, gapReportId),
  })
}

/** Submit an answer; returns STAR feedback + next question (or done). */
export function useSubmitAnswer() {
  return useMutation({
    mutationFn: ({ sessionId, answer }: { sessionId: string; answer: string }) =>
      api.submitAnswer(sessionId, answer),
  })
}

/** Fetch the full interview report/summary for a session. */
export function useInterviewReport(sessionId?: string) {
  return useQuery({
    queryKey: ['interview-report', sessionId],
    queryFn: () => api.interviewReport(sessionId as string),
    enabled: Boolean(sessionId),
  })
}
