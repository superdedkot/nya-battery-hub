'use strict';
(async () => {
  const container = document.getElementById('app');
  function showFailure(error) {
    container.textContent = `Nya Battery Hub: ошибка интерфейса — ${error?.message || error}`;
  }
  addEventListener('error', event => showFailure(event.error || event.message));
  addEventListener('unhandledrejection', event => showFailure(event.reason));
  let disposed = false, busy = false, timer;
  let state = {devices: [], warnings: [], at: null, statusError: '', taskbar: {position: 1000}};
  let ui, root;
  const widgetMode = document.documentElement?.dataset.widget === 'true';
  let context, unsubscribe;
  let polling = false;
  try {
    ui = await Promise.race([
      astra.loadUi({apiVersion: 1}),
      new Promise((_, reject) => setTimeout(() => reject(new Error('UI Kit Astra не ответил за 10 секунд')), 10000))
    ]);
    root = ui.mount(container, null);
  } catch (error) {
    container.textContent = `Не удалось загрузить интерфейс Astra: ${error.message || error}`;
    return;
  }
  const h = ui.h;
  function icon(kind) {
    const paths = {mouse: 'M8 3h8a4 4 0 0 1 4 4v10a5 5 0 0 1-16 0V7a4 4 0 0 1 4-4M12 3v6',
      headset: 'M4 14v-3a8 8 0 0 1 16 0v3M4 13h3v7H4zM17 13h3v7h-3z',
      keyboard: 'M3 6h18v12H3zM6 10h1m3 0h1m3 0h1m3 0h1M7 14h10',
      gamepad: 'M7 7h10l4 11-3 2-4-4h-4l-4 4-3-2 4-11M7 10v5m-2-2h4m7-2h1m1 3h1',
      battery: 'M3 6h16v12H3zM22 10v4M7 10v4m4-4v4m4-4v4'};
    return h('span', {className: 'device-icon', 'aria-hidden': true},
      h('svg', {viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.6,
        strokeLinecap: 'round', strokeLinejoin: 'round'}, h('path', {d: paths[kind] || paths.battery})));
  }
  const metric = (label, value) => h('div', {className: 'stat'}, h('span', null, label), h('strong', null, value));
  function widgetRender() {
    const config = context?.config || {};
    const wanted = (config.device || '').trim().toLocaleLowerCase();
    const devices = state.devices.filter(d => (!config.kind || config.kind === 'all' || d.kind === config.kind) &&
      (!wanted || `${d.name} ${d.id}`.toLocaleLowerCase().includes(wanted)) && (config.disconnected !== false || d.connected));
    const detailed = context?.viewId === 'details';
    root.render(h('div', {className: `widget-body ${context?.formatId === 'compact' && !detailed ? 'compact' : ''}`},
      context?.preview ? h('p', {className: 'muted'}, 'Пример отображения') : null,
      ...devices.map(d => h('section', {key: d.id, className: `widget-row${d.connected ? '' : ' offline'}`},
        h('div', {className: 'card-heading'}, h('div', {className: 'device-title'}, icon(d.kind),
          h('div', null, h('h2', null, d.name), h('p', {className: 'muted'}, d.transport))),
          h('strong', {className: `charge${d.battery !== null && d.battery <= 15 ? ' low' : ''}`}, d.battery == null ? '—' : `${d.battery}%${d.charging ? ' ⚡' : ''}`)),
        d.battery != null ? h('progress', {value: d.battery, max: 100, 'aria-label': `Заряд ${d.name}`}) : null,
        detailed ? h('p', {className: 'muted'}, deviceState(d)) : null,
        config.remaining !== false && d.history?.remainingHours != null ? h('p', {className: 'muted'}, `Осталось ≈ ${duration(d.history.remainingHours)}`) : null,
        detailed ? h('div', {className: 'stats'}, metric('Расход', d.history?.dischargeRatePerHour == null ? 'Недостаточно истории' : `${d.history.dischargeRatePerHour} %/ч`),
          metric('До полного заряда', duration(d.history?.toFullHours))) : null)),
      !devices.length ? h('p', {className: 'muted'}, state.at ? 'Нет устройств по выбранному фильтру' : 'Ожидание данных…') : null,
      state.statusError ? h('p', {role: 'alert', className: 'notice'}, state.statusError) : null,
      state.alertStatus ? h('p', {role: 'status', className: 'notice'}, state.alertStatus) : null,
      !context?.preview && state.at && Date.now()/1000 - state.at > 120 ? h('p', {className: 'muted'}, 'Показания устарели') : null,
      !context?.preview && !detailed ? h(ui.Button, {onClick: async () => {
        try { await astra.widget.openSurface('details'); }
        catch (error) { state.statusError = String(error.message || error); render(); }
      }}, 'Подробнее') : null));
  }
  let rangeHours = 24;
  function duration(hours) {
    if (typeof hours !== 'number') return 'Недостаточно истории';
    const minutes = Math.round(hours * 60);
    return `${Math.floor(minutes / 60)} ч ${minutes % 60} мин (оценка)`;
  }
  function chart(device) {
    const points = device.history?.points || [];
    const end = Date.now() / 1000, start = end - rangeHours * 3600;
    const visible = points.filter(p => p[0] >= start);
    if (!visible.length) return h('p', {className: 'muted'}, 'История пока не накоплена.');
    const segments = [];
    for (const point of visible) {
      if (!segments.length || point[3]) segments.push([]);
      segments[segments.length - 1].push(point);
    }
    const x = t => 28 + (t - start) / (end - start) * 640;
    const y = level => 130 - level * 1.1;
    return h('figure', {className: 'history'},
      h('svg', {viewBox: '0 0 700 158', role: 'img', 'aria-label': `История заряда ${device.name}`},
        ...[0, 50, 100].flatMap(level => [
          h('line', {key: `l${level}`, x1: 28, x2: 668, y1: y(level), y2: y(level), stroke: 'currentColor', opacity: .15}),
          h('text', {key: `t${level}`, x: 0, y: y(level) + 4, fill: 'currentColor', fontSize: 11}, `${level}`)]),
        ...segments.map((segment, i) => h('polyline', {key: i, fill: 'none', stroke: 'var(--color-accent, Highlight)',
          strokeWidth: 2, points: segment.map(p => `${x(p[0])},${y(p[1])}`).join(' ')})),
        ...visible.map((point, i) => h('circle', {key: `p${i}`, cx: x(point[0]), cy: y(point[1]), r: 2,
          fill: point[2] ? 'var(--color-info, #55b8ff)' : 'var(--color-accent, Highlight)'},
          h('title', null, `${new Date(point[0] * 1000).toLocaleString('ru-RU')}: ${point[1]}%${point[2] ? ' · зарядка' : ''}`)))),
      h('figcaption', {className: 'muted'}, `${rangeHours === 24 ? '24 часа' : rangeHours === 72 ? '3 дня' : '7 дней'} · Пропуски наблюдения не соединяются. Синие точки — зарядка.`));
  }
  function deviceState(device) {
    if (state.statusError) return 'Последние данные; ошибка нового опроса';
    if (!device.connected) return 'Нет ответа / отключено';
    if (device.asleep) return 'Спит · последнее известное значение';
    if (device.awaitingReport) return 'Ожидание нового отчёта';
    if (device.full) return 'Полностью заряжено';
    if (device.charging) return 'Зарядка / питание USB';
    if (device.chargingKnown == null) return 'Подключено · состояние зарядки не сообщается';
    return 'Подключено · работа от батареи';
  }
  function render() {
    if (widgetMode) { widgetRender(); return; }
    root.render(h('div', {className: 'hub'},
      h('header', {className: 'hero'}, h('div', {className: 'hero-title'}, icon('battery'), h('div', null,
        h('p', {className: 'eyebrow'}, 'УСТРОЙСТВА · BATTERYHUB'), h('h1', null, 'Nya Battery Hub'),
        h('p', {className: 'muted'}, `${state.devices.filter(d => d.connected).length} подключено · фоновое обновление`))),
        h(ui.Button, {disabled: busy || state.scanning, onClick: refresh}, busy || state.scanning ? 'Читаю устройства…' : 'Обновить')),
      h('div', {className: 'toolbar'}, h('p', {className: `muted${state.scanning ? ' scanning' : ''}`, role: 'status'},
        h('span', {className: 'status-dot'}), state.at
        ? `Опрос: ${new Date(state.at * 1000).toLocaleString('ru-RU')}` : 'Опрос ещё не выполнен'),
      h('div', {className: 'ranges'}, ...[24, 72, 168].map(hours =>
        h(ui.Button, {key: hours, onClick: () => {rangeHours = hours; render();},
          'aria-pressed': rangeHours === hours}, hours === 24 ? '24 часа' : hours === 72 ? '3 дня' : '7 дней')))),
      state.statusError ? h('p', {role: 'alert', className: 'notice'}, state.statusError) : null,
      h('section', {className: 'info'},
        h('label', {className: 'taskbar-toggle'},
          h('input', {type: 'checkbox', role: 'switch', checked: !!state.taskbar?.enabled, disabled: busy,
            onChange: async event => {
              const enabled = event.target.checked;
              busy = true; render();
              try { state = await astra.callBackend('set_taskbar', {enabled}); }
              catch (error) { state.statusError = String(error.message || error); }
              finally { busy = false; if (!disposed) render(); }
            }}), 'Показывать заряд на панели задач Windows'),
        h('p', {className: 'muted'}, 'Крупные значки с процентами слева на панели задач: мышь, наушники, клавиатура и другие устройства. Отключение не останавливает мониторинг.'),
        h('label', {className: 'taskbar-position'}, 'Положение на панели задач',
          h('input', {type: 'range', min: 0, max: 8000, step: 10, disabled: busy,
            'aria-label': 'Отступ от левого края панели задач', value: state.taskbar?.position ?? 1000,
            onChange: async event => {
              const position = Number(event.target.value);
              busy = true;
              try { state = await astra.callBackend('set_taskbar_position', {position}); }
              catch (error) { state.statusError = String(error.message || error); }
              finally { busy = false; if (!disposed) render(); }
            }}),
          h('output', null, `${state.taskbar?.position ?? 1000} px`)),
        state.taskbar?.statusError ? h('p', {role: 'alert'}, state.taskbar.statusError) : null),
      h('div', {className: 'device-grid'}, ...state.devices.map(device => h('section', {className: 'device', key: device.id},
        h('div', {className: 'card-heading'}, h('div', {className: 'device-title'}, icon(device.kind), h('div', null,
          h('h2', null, device.name), h('p', {className: 'muted'}, device.transport))),
        h('div', {className: `charge${device.battery !== null && device.battery <= 15 ? ' low' : ''}`},
          device.battery === null ? device.level || '—' : `${device.battery}%${device.charging ? ' ⚡' : ''}`)),
        device.battery !== null ? h('progress', {max: 100, value: device.battery, 'aria-label': `Заряд ${device.name}`}) : null,
        h('p', {className: 'muted'}, `${device.transport} · ${deviceState(device)}`),
        device.detail ? h('p', null, device.detail) : null,
        device.measuredAt ? h('p', {className: 'muted'}, `Измерение: ${new Date(device.measuredAt * 1000).toLocaleString('ru-RU')}`) : null,
        h('div', {className: 'stats'},
          metric('До разряда', duration(device.history?.remainingHours)),
          metric('Расход', device.history?.dischargeRatePerHour != null ? `${device.history.dischargeRatePerHour} %/ч` : 'Недостаточно истории'),
          metric('До полного заряда', duration(device.history?.toFullHours)),
          metric('Полная автономность', duration(device.history?.batteryLifeHours))),
        chart(device),
        h('details', null, h('summary', null, 'Источник'),
          device.millivolts ? h('p', null, `Напряжение: ${device.millivolts} мВ`) : null,
          h('p', null, device.id), h('p', null, device.source || 'Windows не предоставила процент батареи'),
          h('p', {className: 'muted'}, `Точек: ${device.history?.readings || 0} · наблюдение: ${device.history?.monitoredHours || 0} ч`))))),
      !busy && !state.scanning && !state.statusError && !state.devices.length && state.at ? h('p', null, 'Поддерживаемые устройства не найдены. Проверьте подключение донгла и питание устройства.') : null,
      ...state.warnings.map((text, index) => h('p', {key: index, role: 'status'}, text)),
      h('section', {className: 'info about', 'aria-labelledby': 'about-title'},
        h('div', {className: 'about-heading'},
          h('span', {className: 'about-avatar', 'aria-hidden': true}, '🐾'),
          h('div', null, h('p', {className: 'eyebrow'}, 'НЕМНОГО ОБ АВТОРАХ · МЯУ'),
            h('h2', {id: 'about-title'}, 'Здоров, я Кот.'),
            h('p', {className: 'muted'}, 'А это Nya Battery Hub — немного заботы о заряде твоих девайсов.'))),
        h('p', null, 'Собрал эту адаптацию для Astra, чтобы заряд мышки, клавиатуры и наушников был под лапой. Без лишних движений — и с капелькой мяу.'),
        h('p', {className: 'about-credit'},
          h('strong', null, 'Неофициальная адаптация BatteryHub для Astra. '),
          'Это не официальный релиз и не проект автора оригинального BatteryHub. В основе сборщика — работа ferloom и участников оригинального проекта. Спасибо им за ядро и поддержку устройств! Исходное авторство и лицензия GPL-3.0-or-later сохраняются.'),
        h('nav', {className: 'about-links', 'aria-label': 'Ссылки проекта и авторов'},
          h('a', {className: 'about-link', href: 'https://github.com/ferloom/Wireless-Device-Battery-Monitor', target: '_blank', rel: 'noopener noreferrer'},
            h('strong', null, 'Оригинальный BatteryHub ↗'), h('span', null, 'Исходники и поддерживаемые устройства')),
          h('a', {className: 'about-link', href: 'https://github.com/ferloom', target: '_blank', rel: 'noopener noreferrer'},
            h('strong', null, 'ferloom на GitHub ↗'), h('span', null, 'Автор оригинального проекта')),
          h('a', {className: 'about-link', href: 'https://t.me/super_ded_kot', target: '_blank', rel: 'noopener noreferrer'},
            h('strong', null, 'Телеграм Кота ↗'), h('span', null, '@super_ded_kot · заходи на огонёк'))),
        h('p', {className: 'muted about-note'}, 'Буду рад видеть вас в своём заброшенном Telegram-канале. Там пока тихо, но кот всё ещё где-то рядом. Мяу 🐈')),
      h('footer', {className: 'info'}, h('p', {className: 'muted'}, 'Фоновый опрос раз в минуту, даже с закрытой страницей, пока плагин работает. История хранится локально 7 дней. Прогноз разряда требует минимум часа наблюдения и снижения на 5%. Время опроса не всегда равно времени измерения батареи.'),
      h('p', {className: 'muted'}, 'Astra напомнит голосом при 10% и ниже, затем раз в 10 минут при заряде строго ниже 10%, пока устройство подключено. Нужны разрешение «Говорить» и включённый голос. При подтверждённой зарядке, сне или старых показаниях напоминаний нет. Если драйвер не сообщает зарядку, её начало определить нельзя.'),
      h('a', {href: 'https://github.com/ferloom/Wireless-Device-Battery-Monitor', target: '_blank', rel: 'noopener noreferrer'}, 'Исходное ядро: BatteryHub · GPL-3.0-or-later'))));
  }
  async function refresh() {
    if (busy || disposed) return;
    busy = true;
    render();
    try { state = await backend('refresh'); }
    catch (error) { state = {...state, statusError: String(error.message || error)}; }
    finally { busy = false; if (!disposed) render(); }
  }
  async function backend(method) {
    const response = await astra.callBackend(method, {});
    if (!response || !Array.isArray(response.devices) || !Array.isArray(response.warnings)) {
      throw new Error('Плагин вернул пустой или неверный ответ. Перезапустите Nya Battery Hub после изменения файлов.');
    }
    return response;
  }
  async function poll() {
    if (polling || disposed || (widgetMode && (!context?.active || context.preview))) return;
    polling = true;
    try {
      const next = await backend(widgetMode ? 'widget_snapshot' : 'snapshot');
      if (disposed || (widgetMode && (!context?.active || context.preview))) return;
      state = next;
      if (!widgetMode && !state.scanning && !state.at && !state.statusError) await refresh();
      else if (!disposed) render();
    } catch (error) {
      state.statusError = String(error.message || error);
      if (!disposed) render();
    }
    finally { polling = false; }
    if (!disposed && (!widgetMode || (context?.active && !context.preview))) timer = setTimeout(poll, state.scanning ? 2000 : 10000);
  }
  addEventListener('pagehide', () => {disposed = true; clearTimeout(timer); unsubscribe?.(); root.unmount();}, {once: true});
  render();
  if (widgetMode) {
    function update(next) {
      clearTimeout(timer);
      context = next;
      if (next.preview) state = {devices: [
        {id: 'preview-mouse', name: 'Мышка · пример', kind: 'mouse', battery: 72, connected: true, transport: '2.4 GHz', history: {}},
        {id: 'preview-headset', name: 'Наушники · пример', kind: 'headset', battery: 48, connected: true, transport: 'Bluetooth', history: {}}
      ], warnings: [], statusError: '', at: null};
      else if (state.devices.some(d => d.id.startsWith('preview-'))) state = {devices: [], warnings: [], statusError: '', at: null};
      render();
      if (next.active && !next.preview) void poll();
    }
    try {
      const initial = await astra.widget.getContext();
      if (!disposed) { unsubscribe = astra.widget.onContextChange(update); update(initial); }
    } catch (error) { showFailure(error); }
  } else poll();
})();