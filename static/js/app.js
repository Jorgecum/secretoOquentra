/* ==========================================================================
   Oqentra Group — Utilidades de interfaz en producción (sin estado demo)
   ========================================================================== */
(() => {
  const THEMES = {
    clasica: 'Navidad Clásica',
    elegante: 'Navidad Elegante',
    divertida: 'Navidad Divertida',
    corporativa: 'Navidad Corporativa',
  };

  function showToast(message) {
    let stack = document.getElementById('toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.id = 'toast-stack';
      stack.className = 'toast-stack';
      stack.setAttribute('role', 'status');
      stack.setAttribute('aria-live', 'polite');
      document.body.appendChild(stack);
    }
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    stack.appendChild(toast);
    setTimeout(() => toast.remove(), 3200);
  }

  function applyTheme(themeKey) {
    if (!THEMES[themeKey]) return;
    document.documentElement.setAttribute('data-theme', themeKey);
    document.querySelectorAll('[data-theme-choice]').forEach((btn) => {
      const active = btn.getAttribute('data-theme-choice') === themeKey;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    document.querySelectorAll('[data-theme-label]').forEach((el) => {
      el.textContent = THEMES[themeKey];
    });
    const hidden = document.querySelector("input[name='tema']");
    if (hidden) hidden.value = themeKey;
  }

  async function copyText(text, label = 'Copiado al portapapeles') {
    try {
      await navigator.clipboard.writeText(text);
    } catch (_) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    showToast(label);
  }

  function initScopedSnow() {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.querySelectorAll('.snow-canvas').forEach((canvas) => {
      const ctx = canvas.getContext('2d');
      let w = 0, h = 0;
      const resize = () => {
        const rect = canvas.parentElement.getBoundingClientRect();
        w = canvas.width = Math.max(1, rect.width);
        h = canvas.height = Math.max(1, rect.height);
      };
      resize();
      window.addEventListener('resize', resize);

      const flakes = Array.from({ length: 24 }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        r: 1 + Math.random() * 1.9,
        vy: 0.28 + Math.random() * 0.48,
        vx: (Math.random() - 0.5) * 0.22,
        a: 0.28 + Math.random() * 0.42,
      }));

      const draw = () => {
        if (document.body.getAttribute('data-fx') !== 'off') {
          ctx.clearRect(0, 0, w, h);
          for (const f of flakes) {
            f.x += f.vx;
            f.y += f.vy;
            if (f.y > h + 6) { f.y = -6; f.x = Math.random() * w; }
            if (f.x > w + 6) f.x = -6;
            if (f.x < -6) f.x = w + 6;
            ctx.beginPath();
            ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(241, 245, 249, ${f.a.toFixed(2)})`;
            ctx.fill();
          }
        } else {
          ctx.clearRect(0, 0, w, h);
        }
        requestAnimationFrame(draw);
      };
      draw();
    });
  }

  function fireGoldenConfetti() {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const canvas = document.createElement('canvas');
    canvas.id = 'confetti-canvas';
    document.body.appendChild(canvas);
    const ctx = canvas.getContext('2d');
    const w = (canvas.width = window.innerWidth);
    const h = (canvas.height = window.innerHeight);
    const colors = ['#C8A96A', '#FDE68A', '#D97706', '#FFFFFF', '#F59E0B'];
    const pieces = Array.from({ length: 65 }, () => ({
      x: w / 2 + (Math.random() - 0.5) * 140,
      y: h * 0.42,
      vx: (Math.random() - 0.5) * 9,
      vy: -5 - Math.random() * 8,
      size: 4 + Math.random() * 5,
      color: colors[Math.floor(Math.random() * colors.length)],
      rot: Math.random() * Math.PI * 2,
      vr: (Math.random() - 0.5) * 0.25,
    }));
    const start = performance.now();
    const tick = (now) => {
      const elapsed = now - start;
      ctx.clearRect(0, 0, w, h);
      ctx.globalAlpha = Math.max(0, 1 - elapsed / 2000);
      for (const p of pieces) {
        p.vy += 0.22;
        p.x += p.vx;
        p.y += p.vy;
        p.rot += p.vr;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.65);
        ctx.restore();
      }
      if (elapsed < 2000) requestAnimationFrame(tick);
      else canvas.remove();
    };
    requestAnimationFrame(tick);
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (!el) return;
    el.hidden = false;
    document.body.style.overflow = 'hidden';
    const first = el.querySelector('button, input, select, textarea, a[href]');
    if (first) first.focus();
  }

  function closeModal(el) {
    if (!el) return;
    el.hidden = true;
    if (!document.querySelector('.modal-backdrop:not([hidden])')) document.body.style.overflow = '';
  }

  function initCountdown() {
    const el = document.querySelector('[data-countdown-target]');
    if (!el) return;
    const target = new Date(el.getAttribute('data-countdown-target')).getTime();
    if (Number.isNaN(target)) return;
    const tick = () => {
      const diff = Math.max(0, target - Date.now());
      el.querySelector("[data-cd='d']").textContent = String(Math.floor(diff / 86400000)).padStart(2, '0');
      el.querySelector("[data-cd='h']").textContent = String(Math.floor((diff % 86400000) / 3600000)).padStart(2, '0');
      el.querySelector("[data-cd='m']").textContent = String(Math.floor((diff % 3600000) / 60000)).padStart(2, '0');
      el.querySelector("[data-cd='s']").textContent = String(Math.floor((diff % 60000) / 1000)).padStart(2, '0');
    };
    tick();
    setInterval(tick, 1000);
  }

  function initTabs() {
    document.querySelectorAll('[data-tabs]').forEach((group) => {
      const buttons = group.querySelectorAll('[data-tab-target]');
      buttons.forEach((btn) => {
        btn.addEventListener('click', () => {
          const targetId = btn.getAttribute('data-tab-target');
          buttons.forEach((b) => b.setAttribute('aria-selected', String(b === btn)));
          group.querySelectorAll('.tab-panel').forEach((panel) => {
            panel.hidden = panel.id !== targetId;
          });
        });
      });
    });
  }

  function initAccordions() {
    document.querySelectorAll('.accordion-trigger').forEach((trigger) => {
      trigger.addEventListener('click', () => {
        const expanded = trigger.getAttribute('aria-expanded') === 'true';
        const content = document.getElementById(trigger.getAttribute('aria-controls'));
        trigger.setAttribute('aria-expanded', String(!expanded));
        if (content) content.hidden = expanded;
      });
    });
  }

  function initAdminDrawer() {
    const sidebar = document.getElementById('admin-sidebar');
    const backdrop = document.getElementById('admin-drawer-backdrop');
    if (!sidebar) return;
    const setDrawer = (open) => {
      sidebar.classList.toggle('is-open', open);
      if (backdrop) backdrop.hidden = !open;
      document.body.style.overflow = open ? 'hidden' : '';
    };
    document.getElementById('admin-menu-btn')?.addEventListener('click', () => setDrawer(!sidebar.classList.contains('is-open')));
    backdrop?.addEventListener('click', () => setDrawer(false));
    document.querySelectorAll('[data-admin-section]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const target = btn.getAttribute('data-admin-section');
        document.querySelectorAll('[data-admin-section]').forEach((b) => b.classList.toggle('is-active', b === btn));
        document.querySelectorAll('.admin-panel').forEach((p) => { p.hidden = p.id !== target; });
        setDrawer(false);
      });
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initScopedSnow();
    initCountdown();
    initTabs();
    initAccordions();
    initAdminDrawer();

    document.addEventListener('click', (e) => {
      const themeBtn = e.target.closest('[data-theme-choice]');
      if (themeBtn) { applyTheme(themeBtn.getAttribute('data-theme-choice')); return; }

      const openBtn = e.target.closest('[data-modal-open]');
      if (openBtn) { openModal(openBtn.getAttribute('data-modal-open')); return; }

      const closeBtn = e.target.closest('[data-modal-close]');
      if (closeBtn) { closeModal(closeBtn.closest('.modal-backdrop')); return; }

      if (e.target.classList.contains('modal-backdrop')) { closeModal(e.target); return; }

      const copyBtn = e.target.closest('[data-copy]');
      if (copyBtn) {
        copyText(copyBtn.getAttribute('data-copy'), copyBtn.getAttribute('data-copy-label') || 'Copiado al portapapeles');
        return;
      }

      const editOrgBtn = e.target.closest('[data-edit-org]');
      if (editOrgBtn) {
        document.getElementById('edit-org-id').value = editOrgBtn.dataset.orgId || '';
        document.getElementById('edit-org-name').value = editOrgBtn.dataset.orgName || '';
        document.getElementById('edit-org-email').value = editOrgBtn.dataset.orgEmail || '';
        document.getElementById('edit-org-phone').value = editOrgBtn.dataset.orgPhone || '';
        document.getElementById('edit-org-activo').checked = editOrgBtn.dataset.orgActivo !== '0';
        openModal('modal-editar-org');
        return;
      }

      const editPartBtn = e.target.closest('[data-edit-part]');
      if (editPartBtn) {
        document.getElementById('edit-part-id').value = editPartBtn.dataset.partId || '';
        document.getElementById('edit-part-name').value = editPartBtn.dataset.partName || '';
        document.getElementById('edit-part-email').value = editPartBtn.dataset.partEmail || '';
        document.getElementById('edit-part-phone').value = editPartBtn.dataset.partPhone || '';
        openModal('modal-editar-participante');
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        const open = document.querySelector('.modal-backdrop:not([hidden])');
        if (open) closeModal(open);
      }
    });

    // Django flash messages -> toasts automáticos
    document.querySelectorAll('[data-django-message]').forEach((el) => {
      showToast(el.textContent.trim());
    });

    // Auto-copiar clave temporal recién generada (con fallback execCommand)
    const autoCopyEl = document.querySelector('[data-auto-copy]');
    if (autoCopyEl) {
      copyText(autoCopyEl.getAttribute('data-auto-copy'), 'Clave temporal copiada al portapapeles');
    }

    // Validación instantánea de peso (máx. 2 MB) y formato en inputs de imagen
    document.addEventListener('change', (e) => {
      const input = e.target;
      if (!input.matches('input[type="file"][accept*="image"]')) return;
      const file = input.files?.[0];
      if (!file) return;
      const allowed = ['image/jpeg', 'image/png', 'image/webp'];
      if (file.size > 2 * 1024 * 1024) {
        input.value = '';
        showToast('La imagen supera el límite máximo de 2 MB.');
        return;
      } else if (!allowed.includes(file.type)) {
        input.value = '';
        showToast('Formato no permitido. Usa JPG, PNG o WEBP.');
        return;
      }
      // Vista previa instantánea para cualquier dropzone con data-preview-target
      const previewId = input.dataset.previewTarget;
      if (previewId) {
        const box = document.getElementById(previewId);
        const img = box?.querySelector('img');
        const nameEl = box?.querySelector('[data-file-name]');
        const dz = input.closest('.dropzone');
        const reader = new FileReader();
        reader.onload = (ev) => {
          if (img) img.src = ev.target.result;
          if (nameEl) nameEl.textContent = file.name;
          if (box) box.hidden = false;
          if (dz) dz.hidden = true;
        };
        reader.readAsDataURL(file);
      }
    });

    document.addEventListener('click', (e) => {
      const clearBtn = e.target.closest('[data-clear-preview]');
      if (!clearBtn) return;
      const inputId = clearBtn.dataset.clearPreview;
      const input = document.getElementById(inputId);
      const box = clearBtn.closest('.dropzone-preview');
      const dz = input?.closest('.dropzone');
      if (input) input.value = '';
      if (box) box.hidden = true;
      if (dz) dz.hidden = false;
    });

    // Anima el abanico de 4 temáticas al hacer scroll en móvil/escritorio
    const fans = document.querySelectorAll('.bento-vis-fan');
    if (fans.length && 'IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const fanObs = new IntersectionObserver((entries) => {
        entries.forEach((entry) => entry.target.classList.toggle('is-fanned', entry.isIntersecting));
      }, { threshold: 0.45 });
      fans.forEach((el) => fanObs.observe(el));
    }
  });

  window.Oqentra = { showToast, applyTheme, copyText, openModal, closeModal, fireGoldenConfetti, THEMES };
})();
