// Screenshots come straight from the repository, so they never drift.
import type { Lang } from './copy'

const files = import.meta.glob<ImageMetadata>('../../../docs/screenshots/*.webp', { eager: true, import: 'default' })

/** docs/screenshots/<name>-<mode>[-de].webp. A missing file fails the build. */
export function shot(name: string, mode: 'light' | 'dark', lang: Lang): ImageMetadata {
  const file = `${name}-${mode}${lang === 'de' ? '-de' : ''}.webp`
  const img = files[`../../../docs/screenshots/${file}`]
  if (!img) throw new Error(`missing screenshot docs/screenshots/${file}`)
  return img
}
