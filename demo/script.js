/* snake-game-analyzer — Lightweight static showcase interactions
 * Pure vanilla JS, zero external requests, zero APIs.
 */

(function () {
  'use strict';

  /* 1. Copy-to-clipboard buttons for CLI commands */
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
    } catch (_err) {
      /* ignore */
    }
    document.body.removeChild(ta);
  }

  document.querySelectorAll('[data-copy-target]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var targetId = btn.getAttribute('data-copy-target');
      var target = document.getElementById(targetId);
      if (!target) return;

      var text = target.textContent.trim();
      var onCopied = function () {
        var original = btn.getAttribute('data-label') || 'Copy';
        btn.textContent = 'Copied';
        btn.classList.add('is-copied');
        window.setTimeout(function () {
          btn.textContent = original;
          btn.classList.remove('is-copied');
        }, 1600);
      };

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(onCopied, function () {
          fallbackCopy(text);
          onCopied();
        });
      } else {
        fallbackCopy(text);
        onCopied();
      }
    });
  });

  /* 2. Sample pass SVG switcher (Pass 4 with hook+cut vs Pass 6 full loop) */
  var passButtons = document.querySelectorAll('[data-sample-pass]');
  var passPanels = document.querySelectorAll('[data-sample-panel]');

  passButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var chosen = btn.getAttribute('data-sample-pass');
      passButtons.forEach(function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      passPanels.forEach(function (panel) {
        panel.hidden = panel.getAttribute('data-sample-panel') !== chosen;
      });
    });
  });

  /* 3. Interactive Double-Spiral reference loop segment highlighter */
  var segDescriptions = {
    all: '<strong>Full 90-cell cycle (10 × 9):</strong> Edge (34) → Way in (18) → S-bend (5) → Way out (33). Following every cell makes self-collision impossible because the head only enters cells the tail has already vacated.',
    edge: '<strong>Edge (34 cells):</strong> (2,9) → (1,9) → up col 1 → right row 1 → down col 10 → left row 9 to turn-in cell (3,9).',
    way_in: '<strong>Way in (18 cells):</strong> Up col 3 from (3,9) to (3,3) — never row 2 — then right row 3 to (8,3), down col 8 to (8,7), left row 7 to (5,7).',
    sbend: '<strong>S-bend (5 cells):</strong> (5,6) → (5,5) → (6,5) → down to (6,6) → right to (7,6), then exit <em>always up</em> through (7,5).',
    way_out: '<strong>Way out (33 cells):</strong> Up (7,5)→(7,4), left row 4 to (4,4), down col 4 to (4,8), right row 8 to (9,8), up col 9 to (9,2), left row 2 to (2,2), down col 2 to (2,9).'
  };

  var segButtons = document.querySelectorAll('[data-spiral-seg]');
  var segPaths = document.querySelectorAll('[data-ref-seg]');
  var detailEl = document.getElementById('spiral-segment-detail');

  segButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var seg = btn.getAttribute('data-spiral-seg');
      segButtons.forEach(function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      segPaths.forEach(function (path) {
        var pathSeg = path.getAttribute('data-ref-seg');
        if (seg === 'all' || pathSeg === seg) {
          path.setAttribute('opacity', '1');
          path.setAttribute('stroke-width', seg === 'all' ? '3.5' : '4.8');
        } else {
          path.setAttribute('opacity', '0.18');
          path.setAttribute('stroke-width', '3');
        }
      });
      if (detailEl && segDescriptions[seg]) {
        detailEl.innerHTML = segDescriptions[seg];
      }
    });
  });
})();
