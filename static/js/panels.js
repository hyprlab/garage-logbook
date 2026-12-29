/* The UI kit's panel beside the page (static/ui/js/panel.js), for the page's own
   scripts, which aren't modules: openPanel(id), closePanel(), isPanelOpen(id). */
import { closePanel, isPanelOpen, openPanel } from '../ui/js/panel.js';

Object.assign(window, { closePanel, isPanelOpen, openPanel });
