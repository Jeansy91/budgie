import path from 'node:path'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { defineMdastPlugin } from 'satteri'
import { base, docsDir, repoUrl } from '../site.mjs'

const ALERTS = {
  NOTE: ['Note', 'Hinweis'],
  TIP: ['Tip', 'Tipp'],
  IMPORTANT: ['Important', 'Wichtig'],
  WARNING: ['Warning', 'Warnung'],
  CAUTION: ['Caution', 'Vorsicht'],
}

const BLOB = `${repoUrl}/blob/main/`
const REPO_ROOT = path.dirname(docsDir)

const escapeHtml = (t) => String(t ?? '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')

/**
 * Makes the plain GitHub Markdown in docs/ work as site pages:
 * - removes the first H1 (it is the page title)
 * - rewrites relative links to other docs (`bank-sync.md#x`) to site routes; from a German page,
 *   links to the English-only reference go to its German address (English text, German menus)
 * - rewrites links to files outside docs/ (e.g. ../README.md) to the GitHub view
 * - renders `name-light.webp` as a light/dark pair when `name-dark.webp` exists
 * - rewrites src/href in raw HTML (e.g. a narrow phone screenshot in an <img> tag) the same way
 * - turns the marker of a GitHub alert (`> [!NOTE]`) into a bold label
 * - lowercases routes like Starlight does (ARCHITECTURE.md is served at architecture/)
 */
export function docsLinks() {
  const root = base.replace(/\/$/, '')
  return (factoryCtx) => {
    if (!factoryCtx.fileURL) return null
    const file = fileURLToPath(factoryCtx.fileURL)
    if (!file.startsWith(docsDir + path.sep)) return null
    const german = path.relative(docsDir, file).startsWith(`de${path.sep}`)
    let seenH1 = false
    const rewrite = (url) => {
      if (!url || /^([a-z][a-z0-9+.-]*:|#|\/)/i.test(url)) return url
      const [target, hash = ''] = url.split(/(?=#)/)
      const abs = path.resolve(path.dirname(file), decodeURI(target))
      if (abs.startsWith(docsDir + path.sep)) {
        const rel = path.relative(docsDir, abs).split(path.sep).join('/')
        if (rel.startsWith('screenshots/')) return `${root}/${rel}`
        if (rel.endsWith('.md')) {
          let route = rel.slice(0, -3).toLowerCase().replace(/(^|\/)index$/, '')
          if (german && !rel.includes('/')) route = `de/${route}`
          return `${root}/${route ? route + '/' : ''}${hash}`
        }
        return `${BLOB}docs/${rel}${hash}`
      }
      if (abs.startsWith(REPO_ROOT + path.sep)) {
        return BLOB + path.relative(REPO_ROOT, abs).split(path.sep).join('/') + hash
      }
      return url
    }
    return defineMdastPlugin({
      name: 'budgie-docs-links',
      heading(node, ctx) {
        if (node.depth === 1 && !seenH1) {
          seenH1 = true
          ctx.removeNode(node)
        }
      },
      blockquote(node, ctx) {
        const text = node.children[0]?.children?.[0]
        if (text?.type !== 'text') return
        const m = /^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*/.exec(text.value)
        if (!m) return
        ctx.insertBefore(text, { type: 'strong', children: [{ type: 'text', value: ALERTS[m[1]][german ? 1 : 0] + ': ' }] })
        ctx.setProperty(text, 'value', text.value.slice(m[0].length))
      },
      link(node, ctx) {
        const next = rewrite(node.url)
        if (next !== node.url) ctx.setProperty(node, 'url', next)
      },
      definition(node, ctx) {
        const next = rewrite(node.url)
        if (next !== node.url) ctx.setProperty(node, 'url', next)
      },
      html(node, ctx) {
        const next = node.value.replace(/(\s(?:src|href)=")([^"]*)"/g, (_, attr, url) => `${attr}${rewrite(url)}"`)
        if (next !== node.value) ctx.setProperty(node, 'value', next)
      },
      image(node, ctx) {
        const next = rewrite(node.url)
        const m = /-light(-de)?\.webp$/.exec(node.url)
        const dark = m && node.url.replace(/-light(-de)?\.webp$/, '-dark$1.webp')
        if (dark && existsSync(path.resolve(path.dirname(file), decodeURI(dark)))) {
          const alt = escapeHtml(node.alt)
          const img = (cls, src) => `<img class="${cls}" src="${src}" alt="${alt}" loading="lazy">`
          ctx.replaceNode(node, { type: 'html', value: img('only-light', next) + img('only-dark', rewrite(dark)) })
        } else if (next !== node.url) ctx.setProperty(node, 'url', next)
      },
    })
  }
}
