// Runs before first paint (loaded synchronously from <head>): applies the stored brightness
// (Starlight's key). External file so no inline script is needed.
try {
  var d = document.documentElement
  var m = localStorage.getItem('starlight-theme')
  if (m !== 'light' && m !== 'dark') m = 'auto'
  d.dataset.mode = m
  if (m === 'auto') m = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  d.dataset.theme = m
} catch (e) {
  document.documentElement.dataset.theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}
