/** The copy button of each command (plasma-webpage's Command.astro and the config block in Start.astro). */
export function copyButtons() {
  const said = document.querySelector('#said');
  let timer = 0;
  for (const box of document.querySelectorAll<HTMLElement>('.cmd')) {
    const code = box.querySelector('[data-command]');
    if (!code) continue;
    box.querySelector('button')?.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(code.textContent ?? '');
        const clear = () => {
          document.querySelectorAll('.cmd.done').forEach((done) => done.classList.remove('done'));
          if (said) said.textContent = '';
        };
        clearTimeout(timer);
        clear();
        if (said) said.textContent = 'Copied';
        box.classList.add('done');
        timer = window.setTimeout(clear, 1400);
      } catch {
        getSelection()?.selectAllChildren(code); // no clipboard: leave it selected
      }
    });
  }
}
