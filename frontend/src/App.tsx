import { useRef, useState, type DragEvent } from 'react'

import { uploadJob, zipUrl, type Job, type PickedFile } from './api'
import { fromDrop, fromInput } from './collect'

type Stage =
  | { kind: 'idle' }
  | { kind: 'uploading'; fraction: number }
  | { kind: 'processing' }
  | { kind: 'done'; job: Job }
  | { kind: 'error'; message: string }

export default function App() {
  const [picked, setPicked] = useState<PickedFile[]>([])
  const [stage, setStage] = useState<Stage>({ kind: 'idle' })
  const [dragging, setDragging] = useState(false)
  const folderInput = useRef<HTMLInputElement>(null)
  const filesInput = useRef<HTMLInputElement>(null)

  const busy = stage.kind === 'uploading' || stage.kind === 'processing'
  const folders = new Set(picked.map((p) => p.path.split('/').slice(1, -1).join('/')).filter(Boolean))

  function choose(files: PickedFile[]) {
    setPicked(files)
    setStage(files.length ? { kind: 'idle' } : { kind: 'error', message: 'No había ningún PDF.' })
  }

  async function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    if (!busy) choose(await fromDrop(e.dataTransfer.items))
  }

  async function start() {
    setStage({ kind: 'uploading', fraction: 0 })
    try {
      const job = await uploadJob(picked, (fraction) =>
        setStage(fraction < 1 ? { kind: 'uploading', fraction } : { kind: 'processing' }),
      )
      setStage({ kind: 'done', job })
    } catch (err) {
      setStage({ kind: 'error', message: (err as Error).message })
    }
  }

  function reset() {
    setPicked([])
    setStage({ kind: 'idle' })
  }

  return (
    <div className="page">
      <header>
        <h1>
          <img src="/icon.svg" alt="" className="logo" />
          SignReady
        </h1>
        <p className="muted">Desencripta las facturas y las renombra como CUIT_COD_PV_NRO.pdf</p>
      </header>

      {stage.kind !== 'done' && (
        <section
          className={`drop ${dragging ? 'over' : ''}`}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          {picked.length === 0 ? (
            <>
              <p>Arrastrá acá la carpeta <strong>para procesar</strong>, o elegila:</p>
              <div className="row">
                <button className="primary" onClick={() => folderInput.current?.click()} disabled={busy}>
                  Elegir carpeta
                </button>
                <button onClick={() => filesInput.current?.click()} disabled={busy}>
                  Elegir PDFs sueltos
                </button>
              </div>
              <p className="muted small">Las subcarpetas se mantienen en el resultado.</p>
            </>
          ) : (
            <>
              <p>
                <strong>{picked.length}</strong> PDF{picked.length === 1 ? '' : 's'}
                {folders.size > 0 && ` en ${folders.size} subcarpeta${folders.size === 1 ? '' : 's'}`}
              </p>
              <div className="row">
                <button className="primary" onClick={start} disabled={busy}>
                  Comenzar
                </button>
                <button onClick={reset} disabled={busy}>
                  Cambiar
                </button>
              </div>
            </>
          )}

          {stage.kind === 'uploading' && (
            <Progress label="Subiendo…" value={stage.fraction} />
          )}
          {stage.kind === 'processing' && <Progress label="Procesando…" />}
          {stage.kind === 'error' && <p className="alert error">{stage.message}</p>}
        </section>
      )}

      <input
        ref={folderInput}
        type="file"
        hidden
        webkitdirectory=""
        multiple
        onChange={(e) => e.target.files && choose(fromInput(e.target.files))}
      />
      <input
        ref={filesInput}
        type="file"
        hidden
        accept="application/pdf"
        multiple
        onChange={(e) => e.target.files && choose(fromInput(e.target.files))}
      />

      {stage.kind === 'done' && <Results job={stage.job} onAgain={reset} />}

      <footer className="muted small">Desarrollado por InSoft</footer>
    </div>
  )
}

function Progress({ label, value }: { label: string; value?: number }) {
  return (
    <div className="progress">
      <span>{label}</span>
      <progress value={value} max={1} />
    </div>
  )
}

function Results({ job, onAgain }: { job: Job; onAgain: () => void }) {
  const errors = job.results.filter((r) => !r.ok)
  return (
    <section className="card">
      <div className="summary">
        <span className="pill ok">{job.processed} procesadas</span>
        {job.failed > 0 && <span className="pill error">{job.failed} con error</span>}
      </div>
      <div className="row">
        <a className="button primary" href={zipUrl(job)} download>
          Descargar .zip
        </a>
        <button onClick={onAgain}>Procesar otra carpeta</button>
      </div>
      <p className="muted small">
        Adentro: <code>procesados/</code>, <code>errores/</code>
        {job.failed > 0 && <> y <code>errores.txt</code></>}. El .zip queda disponible una hora.
      </p>

      {errors.length > 0 && (
        <>
          <h2>Errores</h2>
          <ul className="console">
            {errors.map((r) => (
              <li key={r.source}>
                <strong>{r.source}</strong> {r.message}
              </li>
            ))}
          </ul>
        </>
      )}

      <details>
        <summary>Ver todos ({job.results.length})</summary>
        <table>
          <thead>
            <tr>
              <th>Archivo</th>
              <th>Resultado</th>
            </tr>
          </thead>
          <tbody>
            {job.results.map((r) => (
              <tr key={r.source} className={r.ok ? '' : 'bad'}>
                <td>{r.source}</td>
                <td>{r.ok ? r.output?.replace(/^procesados\//, '') : 'Error'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  )
}
