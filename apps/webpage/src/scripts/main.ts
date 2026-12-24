import { drawAll } from './ascii';
import { copyButtons } from './copy';

copyButtons();
// on a small screen the menu closes when it has led somewhere
const menu = document.querySelector<HTMLElement>('#site-menu');
menu?.addEventListener('click', (event) => { if (event.target instanceof HTMLAnchorElement && menu.matches(':popover-open')) menu.hidePopover(); });
void drawAll();
