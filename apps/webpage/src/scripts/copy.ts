/** The copy button of each command (src/components/Command.astro). */
export function copyButtons() {
  const said = document.querySelector('#said');
  for (const box of document.querySelectorAll<HTMLElement>('.cmd')) {
    const code = box.querySelector('[data-command]');
    if (!code) continue;
    box.querySelector('button')?.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(code.textContent ?? '');
        if (said) said.textContent = 'Copied';
        box.classList.add('done');
        setTimeout(() => { box.classList.remove('done'); if (said) said.textContent = ''; }, 1400);
      } catch {
        getSelection()?.selectAllChildren(code); // no clipboard: leave it selected
      }
    });
  }
}
