import type { PickedFile } from './api'

const isPdf = (name: string) => name.toLowerCase().endsWith('.pdf')

/** Los archivos de un `<input>`, con la ruta relativa cuando se eligió una carpeta. */
export function fromInput(list: FileList): PickedFile[] {
  return Array.from(list)
    .filter((f) => isPdf(f.name))
    .map((file) => ({ file, path: file.webkitRelativePath || file.name }))
}

/**
 * Lo que se arrastró a la página. Una carpeta arrastrada no viene como archivos sino como
 * entradas que hay que recorrer a mano; la ruta se arma igual que `webkitRelativePath`, con la
 * carpeta arrastrada adelante, así el backend la trata igual que al selector.
 */
export async function fromDrop(items: DataTransferItemList): Promise<PickedFile[]> {
  const entries = Array.from(items)
    .map((i) => i.webkitGetAsEntry())
    .filter((e): e is FileSystemEntry => e !== null)
  const out: PickedFile[] = []
  for (const entry of entries) await walk(entry, '', out)
  return out
}

async function walk(entry: FileSystemEntry, prefix: string, out: PickedFile[]): Promise<void> {
  const path = prefix ? `${prefix}/${entry.name}` : entry.name
  if (entry.isFile) {
    if (!isPdf(entry.name)) return
    const file = await new Promise<File>((res, rej) => (entry as FileSystemFileEntry).file(res, rej))
    out.push({ file, path })
    return
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader()
  // readEntries devuelve de a tandas (100 en Chrome): hay que llamarlo hasta que venga vacío.
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((res, rej) => reader.readEntries(res, rej))
    if (batch.length === 0) break
    for (const child of batch) await walk(child, path, out)
  }
}
