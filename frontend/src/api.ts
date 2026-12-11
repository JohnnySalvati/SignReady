export interface FileResult {
  source: string
  ok: boolean
  output: string | null
  message: string | null
}

export interface Job {
  id: string
  processed: number
  failed: number
  results: FileResult[]
}

export interface PickedFile {
  file: File
  path: string
}

/**
 * Sube los PDFs y espera el resultado. Es XHR y no `fetch` porque `fetch` todavía no informa
 * el progreso de subida, y con un lote de cien facturas la subida es lo que más tarda.
 */
export function uploadJob(
  files: PickedFile[],
  onUploadProgress: (fraction: number) => void,
): Promise<Job> {
  const form = new FormData()
  for (const { file, path } of files) {
    form.append('files', file, file.name)
    form.append('paths', path)
  }

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/api/jobs')
    xhr.responseType = 'json'
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onUploadProgress(e.loaded / e.total)
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve(xhr.response as Job)
      else {
        const detail = (xhr.response as { detail?: unknown } | null)?.detail
        reject(new Error(typeof detail === 'string' ? detail : `Error ${xhr.status}`))
      }
    }
    xhr.onerror = () => reject(new Error('No se pudo conectar con el servidor.'))
    xhr.send(form)
  })
}

export const zipUrl = (job: Job) => `/api/jobs/${job.id}/zip`
