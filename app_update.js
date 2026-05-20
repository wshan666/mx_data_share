(function () {
  const MODAL_ID = 'zhuaniuAppUpdateModal';
  const VERSION_BADGE_ID = 'zhuaniuAppVersionBadge';

  function isNativeApp() {
    const cap = window.Capacitor;
    if (!cap) return false;
    if (typeof cap.isNativePlatform === 'function') return cap.isNativePlatform();
    if (typeof cap.getPlatform === 'function') return cap.getPlatform() !== 'web';
    return !!(cap.Plugins && cap.Plugins.App);
  }

  async function getAppInfo() {
    const cap = window.Capacitor;
    const plugin = cap && cap.Plugins && cap.Plugins.App;
    if (!plugin || typeof plugin.getInfo !== 'function') return null;
    try {
      return await plugin.getInfo();
    } catch (err) {
      return null;
    }
  }

  function injectStyle() {
    if (document.getElementById('zhuaniuAppUpdateStyle')) return;
    const style = document.createElement('style');
    style.id = 'zhuaniuAppUpdateStyle';
    style.textContent = `
      .app-update-mask{position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:20px;background:rgba(15,23,42,.52);backdrop-filter:blur(8px)}
      .app-update-dialog{width:min(100%,380px);border-radius:14px;background:#fff;color:#101828;box-shadow:0 24px 70px rgba(15,23,42,.28);overflow:hidden}
      .app-update-head{padding:18px 18px 12px;border-bottom:1px solid #eef2f6}
      .app-update-head h3{margin:0;font-size:18px;line-height:1.35}
      .app-update-body{padding:14px 18px 16px;font-size:14px;line-height:1.65;color:#475467}
      .app-update-body strong{color:#101828}
      .app-update-meta{margin-top:10px;padding:10px 12px;border-radius:10px;background:#f8fafc;font-size:12px;color:#667085}
      .app-update-actions{display:flex;gap:10px;padding:0 18px 18px}
      .app-update-actions button,.app-update-actions a{flex:1;display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:8px 12px;border-radius:10px;border:0;text-decoration:none;font-size:14px;font-weight:700}
      .app-update-primary{background:#1677ff;color:#fff}
      .app-update-secondary{background:#eef4ff;color:#0958d9}
      .app-update-required .app-update-secondary{display:none}
      .app-logout-button{position:fixed;right:14px;top:calc(env(safe-area-inset-top,0px) + 12px);z-index:8888;display:inline-flex;align-items:center;justify-content:center;min-height:34px;padding:7px 12px;border:1px solid rgba(16,24,40,.12);border-radius:999px;background:rgba(255,255,255,.94);color:#344054;box-shadow:0 8px 22px rgba(15,23,42,.14);font-size:12px;font-weight:700;backdrop-filter:blur(10px)}
      .app-logout-button:active{transform:translateY(1px)}
      .app-version-badge{position:fixed;left:14px;top:calc(env(safe-area-inset-top,0px) + 12px);z-index:8887;display:inline-flex;align-items:center;max-width:calc(100vw - 120px);min-height:30px;padding:6px 10px;border:1px solid rgba(16,24,40,.10);border-radius:999px;background:rgba(255,255,255,.88);color:#475467;box-shadow:0 8px 22px rgba(15,23,42,.12);font-size:11px;font-weight:800;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;backdrop-filter:blur(10px)}
      .app-announcement{position:fixed;left:12px;right:12px;top:calc(env(safe-area-inset-top,0px) + 58px);z-index:8890;max-width:720px;margin:0 auto;padding:12px 48px 12px 14px;border:1px solid #dbeafe;border-left:4px solid #1677ff;border-radius:12px;background:rgba(255,255,255,.96);color:#101828;box-shadow:0 12px 28px rgba(15,23,42,.16);backdrop-filter:blur(10px)}
      .app-announcement.success{border-color:#bbf7d0;border-left-color:#16a34a}
      .app-announcement.warning{border-color:#fed7aa;border-left-color:#f97316}
      .app-announcement.danger{border-color:#fecaca;border-left-color:#dc2626}
      .app-announcement-title{font-size:14px;font-weight:800;line-height:1.35}
      .app-announcement-body{margin-top:4px;font-size:13px;line-height:1.55;color:#475467;white-space:pre-wrap}
      .app-announcement-close{position:absolute;right:8px;top:8px;z-index:8891;display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border:1px solid rgba(16,24,40,.08);border-radius:999px;background:#f2f4f7;color:transparent;font-size:0;line-height:1;box-shadow:0 4px 12px rgba(15,23,42,.12);-webkit-appearance:none;appearance:none}
      .app-announcement-close::before,.app-announcement-close::after{content:"";position:absolute;width:14px;height:2px;border-radius:999px;background:#344054}
      .app-announcement-close::before{transform:rotate(45deg)}
      .app-announcement-close::after{transform:rotate(-45deg)}
      .app-announcement-close:active{transform:translateY(1px);background:#e5e7eb}
      @media(min-width:900px){.app-logout-button{top:14px;right:18px}.app-version-badge{top:14px;left:18px}}
    `;
    document.head.appendChild(style);
  }

  function buildVersionLabel(appInfo) {
    if (!appInfo) return '';
    const version = appInfo.version || '';
    const build = appInfo.build || '';
    if (!version && !build) return '';
    return `${version || '--'}${build ? ` (${build})` : ''}`;
  }

  async function injectVersionBadge() {
    if (!isNativeApp()) return;
    if (document.getElementById(VERSION_BADGE_ID)) return;
    const appInfo = await getAppInfo();
    const label = buildVersionLabel(appInfo);
    if (!label) return;
    injectStyle();
    const badge = document.createElement('div');
    badge.id = VERSION_BADGE_ID;
    badge.className = 'app-version-badge';
    badge.textContent = `鐗堟湰 ${label}`;
    badge.title = `褰撳墠鐗堟湰 ${label}`;
    document.body.appendChild(badge);
  }

  function showUpdateDialog(update, appInfo) {
    if (document.getElementById(MODAL_ID)) return;
    injectStyle();
    const modal = document.createElement('div');
    modal.id = MODAL_ID;
    modal.className = 'app-update-mask' + (update.required ? ' app-update-required' : '');
    const latest = update.versionLabel || [update.latestVersion, update.latestBuild ? `(${update.latestBuild})` : ''].filter(Boolean).join(' ');
    const current = [appInfo.version || update.clientVersion || '', appInfo.build || update.clientBuild || ''].filter(Boolean).join(' / ');
    modal.innerHTML = `
      <div class="app-update-dialog" role="dialog" aria-modal="true" aria-labelledby="appUpdateTitle">
        <div class="app-update-head">
          <h3 id="appUpdateTitle">${update.required ? '闇€瑕佹洿鏂板悗缁х画浣跨敤' : '鍙戠幇鏂扮増鏈?}</h3>
        </div>
        <div class="app-update-body">
          <div>${escapeHtml(update.message || '鍙戠幇鏂扮増鏈紝璇疯嚦鍏ㄨ兘绛?Ai Tools 婧愪笅杞芥洿鏂拌蒋浠躲€?)}</div>
          <div style="margin-top:8px"><strong>${escapeHtml(update.downloadHint || '璇锋墦寮€鍏ㄨ兘绛撅紝杩涘叆 Ai Tools 婧愶紝涓嬭浇骞惰鐩栧畨瑁呮渶鏂扮増銆?)}</strong></div>
          <div class="app-update-meta">
            褰撳墠鐗堟湰锛?{escapeHtml(current || '--')}<br>
            鏈€鏂扮増鏈細${escapeHtml(latest || '--')}<br>
            涓嬭浇婧愶細${escapeHtml(update.sourceName || 'Ai Tools')}
          </div>
        </div>
        <div class="app-update-actions">
          <button class="app-update-primary" type="button" data-copy-source>澶嶅埗婧愬湴鍧€</button>
          <button class="app-update-secondary" type="button" data-close-update>绋嶅悗鏇存柊</button>
        </div>
      </div>
    `;
    modal.querySelector('[data-copy-source]').addEventListener('click', async () => {
      const text = update.repoUrl || '';
      try {
        await navigator.clipboard.writeText(text);
        modal.querySelector('[data-copy-source]').textContent = '宸插鍒舵簮鍦板潃';
      } catch (err) {
        modal.querySelector('[data-copy-source]').textContent = '璇峰埌鍏ㄨ兘绛炬洿鏂?;
      }
    });
    const closeBtn = modal.querySelector('[data-close-update]');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => modal.remove());
    }
    document.body.appendChild(modal);
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, ch => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    }[ch]));
  }

  async function checkAppUpdate() {
    if (!isNativeApp()) return;
    const appInfo = await getAppInfo();
    if (!appInfo || !appInfo.build) return;
    const params = new URLSearchParams({
      client_build: appInfo.build || '',
      client_version: appInfo.version || ''
    });
    try {
      const resp = await fetch(`/api/app-update-info?${params.toString()}`, {
        cache: 'no-store',
        credentials: 'include'
      });
      if (!resp.ok) return;
      const update = await resp.json();
      if (update && (update.required || update.updateAvailable)) {
        showUpdateDialog(update, appInfo);
      }
    } catch (err) {}
  }

  function shouldShowLogout() {
    const path = window.location.pathname || '';
    if (path.endsWith('/login.html')) return false;
    if (path.includes('/ota/')) return false;
    return true;
  }

  function injectLogoutButton() {
    if (!shouldShowLogout()) return;
    if (document.getElementById('zhuaniuLogoutButton')) return;
    injectStyle();
    const btn = document.createElement('button');
    btn.id = 'zhuaniuLogoutButton';
    btn.className = 'app-logout-button';
    btn.type = 'button';
    btn.textContent = '閫€鍑虹櫥褰?;
    btn.addEventListener('click', async () => {
      if (!window.confirm('纭畾閫€鍑哄綋鍓嶈处鍙峰悧锛?)) return;
      btn.disabled = true;
      btn.textContent = '閫€鍑轰腑...';
      try {
        await fetch('/api/auth/logout', {
          method: 'POST',
          cache: 'no-store',
          credentials: 'include'
        });
      } catch (err) {}
      try {
        localStorage.removeItem('mx_saved_account');
      } catch (err) {}
      window.location.href = `/login.html?next=${encodeURIComponent('/index.html')}`;
    });
    document.body.appendChild(btn);
  }

  function shouldShowAnnouncement() {
    const path = window.location.pathname || '';
    if (path.endsWith('/login.html')) return false;
    if (path.includes('/ota/')) return false;
    return true;
  }

  function showAnnouncement(announcement) {
    if (!announcement || announcement.enabled === false || !announcement.body) return;
    if (document.getElementById('zhuaniuAnnouncement')) return;
    const stamp = announcement.updated_at || `${announcement.title || ''}:${announcement.body || ''}`;
    const dismissKey = `zhuaniu_announcement_dismissed_${stamp}`;
    try {
      if (localStorage.getItem(dismissKey) === '1') return;
    } catch (err) {}
    injectStyle();
    const box = document.createElement('div');
    box.id = 'zhuaniuAnnouncement';
    box.className = `app-announcement ${announcement.level || 'info'}`;
    box.innerHTML = `
      <div class="app-announcement-title">${escapeHtml(announcement.title || '鍏憡')}</div>
      <div class="app-announcement-body">${escapeHtml(announcement.body || '')}</div>
      <button class="app-announcement-close" type="button" aria-label="鍏抽棴鍏憡">脳</button>
    `;
    box.querySelector('.app-announcement-close').addEventListener('click', () => {
      try {
        localStorage.setItem(dismissKey, '1');
      } catch (err) {}
      box.remove();
    });
    document.body.appendChild(box);
  }

  async function checkAnnouncement() {
    if (!shouldShowAnnouncement()) return;
    try {
      const resp = await fetch('/api/announcement', {
        cache: 'no-store',
        credentials: 'include'
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (data && data.ok) showAnnouncement(data.announcement);
    } catch (err) {}
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      injectLogoutButton();
      injectVersionBadge();
      checkAnnouncement();
      checkAppUpdate();
    }, { once: true });
  } else {
    injectLogoutButton();
    injectVersionBadge();
    checkAnnouncement();
    checkAppUpdate();
  }
})();



