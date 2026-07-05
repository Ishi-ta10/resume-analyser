import { useMutation } from '@tanstack/react-query'

import { api } from '../lib/api'

/** Upload + parse a resume file. Returns the resume id and parsed fields. */
export function useResumeUpload() {
  return useMutation({
    mutationFn: ({ file, userId }: { file: File; userId?: string }) => api.uploadResume(file, userId),
  })
}
