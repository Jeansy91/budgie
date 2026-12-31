// The landing page demo (components/Demo.astro): choose a category, the second payment to the same
// shop follows 600 ms later, and the bars move.
const root = document.querySelector<HTMLElement>('[data-demo]')

if (root) {
  const q = <T extends HTMLElement = HTMLElement>(s: string) => root.querySelector<T>(s)!
  const steps = JSON.parse(root.dataset.steps!) as Record<'ask' | 'rest' | 'all', { amount: string; width: string }>
  const status = q('[data-status]')
  const slot = q('[data-slot]')
  const again = q('[data-again]')
  let timer = 0

  const show = (selector: string, on: boolean) => q(selector).classList.toggle('off', !on)

  /** 0: nothing picked, 1: you picked, 2: the second payment followed. */
  function render(step: 0 | 1 | 2, choice = '') {
    root!.querySelectorAll('[data-chosen]').forEach((el) => (el.textContent = choice))
    show('[data-before]', step === 0)
    show('[data-after]', step > 0)
    show('[data-follow-before]', step < 2)
    show('[data-follow-after]', step === 2)
    show('[data-rest]', step === 1)
    show('[data-again]', step > 0)
    const bar = step === 1 ? steps.ask : steps.all
    slot.dataset.cat = step === 0 ? 'open' : 'chosen'
    q('[data-slot-label]').textContent = step === 0 ? root!.dataset.openLabel! : choice
    q('[data-slot-amount]').textContent = bar.amount
    q('[data-slot-fill]').style.width = bar.width
    status.textContent = step === 2 ? root!.dataset.done! : root!.dataset.hint!
  }

  root.querySelectorAll<HTMLButtonElement>('[data-choice]').forEach((button) =>
    button.addEventListener('click', () => {
      const choice = button.dataset.choice!
      render(1, choice)
      // The button is gone now: keep the focus in the row.
      q('[data-result]').focus({ preventScroll: true })
      timer = window.setTimeout(() => render(2, choice), 600)
    }),
  )
  again.addEventListener('click', () => {
    clearTimeout(timer)
    render(0)
    q('[data-choice]').focus({ preventScroll: true })
  })
}
