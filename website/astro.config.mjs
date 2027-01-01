import path from 'node:path'
import { cpSync, existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'astro/config'
import starlight from '@astrojs/starlight'
import { satteri } from '@astrojs/markdown-satteri'
import { externalizeScripts } from './src/plugins/externalize-scripts.mjs'
import { docsLinks } from './src/plugins/docs-links.mjs'
import { base, docsDir, repoUrl, site } from './src/site.mjs'

// Serves docs/screenshots at <base>/screenshots/ (dev) and copies them into dist (build).
const screenshotsDir = path.join(docsDir, 'screenshots')
const screenshots = {
  name: 'budgie-screenshots',
  hooks: {
    'astro:server:setup': ({ server }) => {
      const prefix = (base === '/' ? '' : base) + '/screenshots/'
      server.middlewares.use((req, res, next) => {
        const url = (req.url || '').split('?')[0]
        if (!url.startsWith(prefix)) return next()
        const f = path.join(screenshotsDir, path.basename(decodeURI(url)))
        if (!f.endsWith('.webp') || !existsSync(f)) return next()
        res.setHeader('Content-Type', 'image/webp')
        res.end(readFileSync(f))
      })
    },
    'astro:build:done': ({ dir }) => {
      cpSync(screenshotsDir, path.join(fileURLToPath(dir), 'screenshots'), { recursive: true })
    },
  },
}

// Sidebar order of the guides.
const admin = [
  'installation',
  'reverse-proxy',
  'configuration',
  'first-steps',
  'users',
  'bank-access',
  'language-model',
  'backup-and-updates',
  'privacy',
  'troubleshooting',
]
const user = [
  'getting-started',
  'overview',
  'budgets',
  'reports',
  'transactions',
  'categorization',
  'bank-sync',
  'csv-import',
  'amazon-and-paypal',
  'receipts',
  'accounts',
  'settings',
]
const reference = ['architecture']

const guide = (dir, slugs) => [
  { slug: dir, label: 'Overview', translations: { de: 'Übersicht' } },
  ...slugs.map((s) => ({ slug: `${dir}/${s}` })),
]

export default defineConfig({
  site,
  base,
  trailingSlash: 'always',
  build: { inlineStylesheets: 'never' },
  vite: {
    build: { assetsInlineLimit: 0 },
    // The landing page reads the screenshots from the repository.
    server: { fs: { allow: ['..'] } },
  },
  markdown: { processor: satteri({ mdastPlugins: [docsLinks()] }) },
  integrations: [
    screenshots,
    externalizeScripts(),
    starlight({
      title: 'Budgie',
      description: 'A self-hosted budget book for German bank accounts that runs on your own server.',
      favicon: '/favicon.svg',
      social: [{ icon: 'github', label: 'GitHub', href: repoUrl }],
      pagination: false,
      defaultLocale: 'root',
      locales: {
        root: { label: 'English', lang: 'en' },
        de: { label: 'Deutsch', lang: 'de' },
      },
      customCss: [
        '@fontsource-variable/inter',
        './src/styles/tokens.css',
        './src/styles/starlight.css',
        './src/styles/landing.css',
      ],
      expressiveCode: {
        styleOverrides: {
          borderRadius: '12px',
          borderColor: 'var(--bg-line)',
          frames: { shadowColor: 'transparent' },
        },
      },
      components: {
        FallbackContentNotice: './src/components/FallbackContentNotice.astro',
        Footer: './src/components/Footer.astro',
        Header: './src/components/Header.astro',
        LanguageSelect: './src/components/LanguageSelect.astro',
        MobileMenuFooter: './src/components/MobileMenuFooter.astro',
        PageTitle: './src/components/PageTitle.astro',
        SiteTitle: './src/components/SiteTitle.astro',
        SocialIcons: './src/components/SocialIcons.astro',
        ThemeProvider: './src/components/ThemeProvider.astro',
        ThemeSelect: './src/components/ThemeSelect.astro',
      },
      head: [
        { tag: 'meta', attrs: { property: 'og:image', content: new URL(base.replace(/\/$/, '') + '/og.png', site).href } },
        { tag: 'meta', attrs: { name: 'twitter:card', content: 'summary_large_image' } },
      ],
      sidebar: [
        { label: 'Admin guide', translations: { de: 'Admin-Handbuch' }, items: guide('admin', admin) },
        { label: 'User guide', translations: { de: 'Benutzerhandbuch' }, items: guide('user', user) },
        { label: 'Reference', translations: { de: 'Referenz' }, items: reference.map((slug) => ({ slug })) },
      ],
    }),
  ],
})
