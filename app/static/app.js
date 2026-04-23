/**
 * Finance Guru — Frontend Application
 */

// ─── State ──────────────────────────────────
let reports = [];
let currentReport = null;
let scanPolling = null;
let chartInstance = null;

// ─── API Helper ─────────────────────────────
async function api(method, path, body = null) {
    const opts = { method, headers: {} };
    if (body instanceof FormData) {
        opts.body = body;
    } else if (body) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
    }
    const res = await fetch(`/api${path}`, opts);
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || err.message || 'API Error');
    }
    return res.json();
}

// ─── Formatierung ───────────────────────────
function currency(amount) {
    return new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' }).format(amount);
}

function fileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
}

function shortDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

// ─── Navigation ─────────────────────────────
function showView(viewId) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    const view = document.getElementById('view-' + viewId);
    const nav = document.getElementById('nav-' + viewId);
    if (view) view.classList.add('active');
    if (nav) nav.classList.add('active');

    if (viewId === 'dashboard') loadDashboard();
    else if (viewId === 'upload') loadFiles();
    else if (viewId === 'reports') loadReports();
}

// ─── Dashboard ──────────────────────────────
async function loadDashboard() {
    try {
        reports = await api('GET', '/reports');
        renderDashboardStats();
        renderDashboardChart();
        renderInsights();
        renderRecentReports();
    } catch (e) { console.error('Dashboard load failed:', e); }
}

function renderDashboardStats() {
    let totalIncome = 0, totalExpenses = 0;
    reports.forEach(r => {
        totalIncome += r.summary?.total_income || 0;
        totalExpenses += r.summary?.total_expenses || 0;
    });
    document.getElementById('stat-income').textContent = currency(totalIncome);
    document.getElementById('stat-expenses').textContent = currency(totalExpenses);
    document.getElementById('stat-net').textContent = currency(totalIncome - totalExpenses);
    document.getElementById('stat-reports').textContent = reports.length;
}

function renderDashboardChart() {
    const empty = document.getElementById('chart-empty');
    const canvas = document.getElementById('chart-categories');
    if (!reports.length) { empty.style.display = 'flex'; canvas.style.display = 'none'; return; }
    empty.style.display = 'none'; canvas.style.display = 'block';

    // Kategorien aggregieren
    const cats = {};
    reports.forEach(r => {
        Object.entries(r.categories || {}).forEach(([name, data]) => {
            if (!cats[name]) cats[name] = 0;
            cats[name] += Math.abs(data.total || 0);
        });
    });

    // Nur Ausgaben (Einkommen rausfiltern)
    delete cats['Gehalt/Einkommen'];
    delete cats['Salary/Income'];
    const sorted = Object.entries(cats).sort((a, b) => b[1] - a[1]);
    if (!sorted.length) { empty.style.display = 'flex'; canvas.style.display = 'none'; return; }

    const colors = [
        '#10b981', '#6366f1', '#f59e0b', '#ef4444', '#8b5cf6',
        '#ec4899', '#14b8a6', '#f97316', '#06b6d4', '#84cc16',
        '#e879f9', '#fb923c', '#22d3ee', '#a3e635'
    ];

    if (chartInstance) chartInstance.destroy();
    chartInstance = new Chart(canvas, {
        type: 'doughnut',
        data: {
            labels: sorted.map(s => s[0]),
            datasets: [{
                data: sorted.map(s => s[1]),
                backgroundColor: colors.slice(0, sorted.length),
                borderWidth: 0,
                hoverOffset: 8
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '65%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { color: '#94a3b8', padding: 16, usePointStyle: true, pointStyleWidth: 10, font: { size: 12, family: 'Inter' } }
                },
                tooltip: {
                    callbacks: { label: ctx => `${ctx.label}: ${currency(ctx.raw)}` },
                    backgroundColor: '#1e293b', titleColor: '#e2e8f0', bodyColor: '#94a3b8',
                    borderColor: 'rgba(255,255,255,0.1)', borderWidth: 1, cornerRadius: 8, padding: 12
                }
            }
        }
    });
}

function renderInsights() {
    const container = document.getElementById('insights-container');
    if (!reports.length) { container.innerHTML = '<div class="empty-state-small"><p>No recommendations available</p></div>'; return; }

    // Neuesten Report mit Insights finden
    const latest = reports[0];
    // Lade den vollen Report für Insights
    api('GET', `/reports/${latest.id}`).then(full => {
        const ins = full.insights || {};
        let html = '';
        if (ins.summary_text) html += `<div class="summary-text">${ins.summary_text}</div>`;
        (ins.anomalies || []).forEach(a => {
            html += `<div class="insight-item"><div class="insight-icon anomaly">⚠</div><div>${a}</div></div>`;
        });
        (ins.recommendations || []).forEach(r => {
            html += `<div class="insight-item"><div class="insight-icon tip">💡</div><div>${r}</div></div>`;
        });
        if (!html) html = '<div class="empty-state-small"><p>No recommendations</p></div>';
        container.innerHTML = html;
    }).catch(() => {});
}

function renderRecentReports() {
    const container = document.getElementById('recent-reports');
    if (!reports.length) { container.innerHTML = '<div class="empty-state-small"><p>No reports available</p></div>'; return; }

    container.innerHTML = reports.slice(0, 5).map(r => `
        <div class="file-item" style="cursor:pointer" onclick="openReport('${r.id}')">
            <div class="file-info">
                <div class="file-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg></div>
                <div>
                    <div class="file-name">${r.filename}</div>
                    <div class="file-meta">${r.created_at_display || shortDate(r.created_at)} · ${r.summary?.transaction_count || 0} Transactions</div>
                </div>
            </div>
            <span style="font-size:0.85rem;font-weight:600;color:${(r.summary?.net || 0) >= 0 ? 'var(--accent)' : 'var(--danger)'}">${currency(r.summary?.net || 0)}</span>
        </div>
    `).join('');
}

// ─── Reports ────────────────────────────────
async function loadReports() {
    try {
        reports = await api('GET', '/reports');
        const container = document.getElementById('reports-list');
        if (!reports.length) {
            container.innerHTML = '<div class="empty-state"><svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.3"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg><h3>No reports available</h3><p>Upload CSV files and start a scan</p></div>';
            return;
        }
        container.innerHTML = reports.map(r => {
            const health = r.financial_health || '';
            return `
            <div class="report-card" onclick="openReport('${r.id}')">
                <div class="report-card-header">
                    <div>
                        <div class="report-card-title">${r.filename}</div>
                        <div class="report-card-date">${r.created_at_display || shortDate(r.created_at)}</div>
                    </div>
                    <button class="btn btn-sm btn-danger" onclick="event.stopPropagation();deleteReport('${r.id}')">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    </button>
                </div>
                <div class="report-card-stats">
                    <div class="report-stat"><span class="report-stat-label">Income</span><span class="report-stat-value income">${currency(r.summary?.total_income || 0)}</span></div>
                    <div class="report-stat"><span class="report-stat-label">Expenses</span><span class="report-stat-value expenses">${currency(r.summary?.total_expenses || 0)}</span></div>
                </div>
                <div class="report-card-footer">
                    <span style="font-size:0.8rem;color:var(--text-muted)">${r.summary?.transaction_count || 0} Transactions</span>
                    ${health ? `<span class="health-badge ${health}">${health}</span>` : ''}
                </div>
            </div>`;
        }).join('');
    } catch (e) { console.error('Reports load failed:', e); }
}

async function openReport(id) {
    try {
        currentReport = await api('GET', `/reports/${id}`);
        renderReportDetail();
        document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
        document.getElementById('view-report-detail').classList.add('active');
        document.getElementById('nav-reports').classList.add('active');
    } catch (e) { alert('Report could not be loaded: ' + e.message); }
}

function renderReportDetail() {
    const r = currentReport;
    if (!r) return;
    document.getElementById('report-detail-title').textContent = r.filename;
    document.getElementById('report-detail-subtitle').textContent = `Created at ${r.created_at_display || shortDate(r.created_at)} · ${r.summary?.transaction_count || 0} Transactions`;

    const s = r.summary || {};
    const ins = r.insights || {};
    const netClass = (s.net || 0) >= 0 ? 'net-positive' : 'net-negative';

    let html = '';

    // Stats
    html += `<div class="report-detail-stats">
        <div class="detail-stat"><div class="detail-stat-value income">${currency(s.total_income || 0)}</div><div class="detail-stat-label">Income</div></div>
        <div class="detail-stat"><div class="detail-stat-value expenses">${currency(s.total_expenses || 0)}</div><div class="detail-stat-label">Expenses</div></div>
        <div class="detail-stat"><div class="detail-stat-value ${netClass}">${currency(s.net || 0)}</div><div class="detail-stat-label">Net</div></div>
    </div>`;

    // Summary Text
    if (ins.summary_text) html += `<div class="summary-text">${ins.summary_text}</div>`;

    // Charts + Insights Grid
    html += '<div class="report-detail-grid">';

    // Category Chart
    html += '<div class="card"><div class="card-header"><h2>Categories</h2></div><div class="card-body"><canvas id="detail-chart" style="max-height:300px"></canvas></div></div>';

    // Insights & Subscriptions
    html += '<div>';

    // Anomalien
    const anomalies = ins.anomalies || [];
    const recs = ins.recommendations || [];
    if (anomalies.length || recs.length) {
        html += '<div class="card" style="margin-bottom:1.25rem"><div class="card-header"><h2>Insights</h2></div><div class="card-body">';
        anomalies.forEach(a => { html += `<div class="insight-item"><div class="insight-icon anomaly">⚠</div><div>${a}</div></div>`; });
        recs.forEach(r => { html += `<div class="insight-item"><div class="insight-icon tip">💡</div><div>${r}</div></div>`; });
        html += '</div></div>';
    }

    // Abos
    const subs = r.subscriptions || [];
    if (subs.length) {
        html += '<div class="card"><div class="card-header"><h2>Subscriptions</h2></div><div class="card-body">';
        subs.forEach(s => { html += `<div class="sub-item"><span>${s.name}</span><span class="sub-amount">${currency(s.amount)}</span></div>`; });
        html += '</div></div>';
    }

    html += '</div></div>';

    // Transactions Table
    const txs = r.transactions || [];
    if (txs.length) {
        html += `<div class="card report-detail-full"><div class="card-header"><h2>Transactions (${txs.length})</h2></div><div class="card-body">
            <input type="text" class="tx-search" placeholder="Search transactions..." oninput="filterTransactions(this.value)">
            <div style="overflow-x:auto"><table class="tx-table" id="tx-table"><thead><tr><th>Date</th><th>Description</th><th>Category</th><th style="text-align:right">Amount</th></tr></thead><tbody>`;
        txs.forEach(tx => {
            const amtClass = tx.amount >= 0 ? 'amount-positive' : 'amount-negative';
            html += `<tr><td>${tx.date}</td><td>${tx.description}</td><td><span class="tx-category">${tx.category}</span></td><td style="text-align:right" class="${amtClass}">${currency(tx.amount)}</td></tr>`;
        });
        html += '</tbody></table></div></div></div>';
    }

    document.getElementById('report-detail-content').innerHTML = html;

    // Chart rendern
    setTimeout(() => {
        const canvas = document.getElementById('detail-chart');
        if (!canvas) return;
        const cats = r.categories || {};
        const entries = Object.entries(cats).filter(([k]) => k !== 'Gehalt/Einkommen' && k !== 'Salary/Income').sort((a, b) => Math.abs(b[1].total) - Math.abs(a[1].total));
        const colors = ['#10b981','#6366f1','#f59e0b','#ef4444','#8b5cf6','#ec4899','#14b8a6','#f97316','#06b6d4','#84cc16','#e879f9','#fb923c','#22d3ee','#a3e635'];
        new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: entries.map(e => e[0]),
                datasets: [{ data: entries.map(e => Math.abs(e[1].total)), backgroundColor: colors.slice(0, entries.length), borderWidth: 0 }]
            },
            options: {
                responsive: true, maintainAspectRatio: false, cutout: '60%',
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#94a3b8', padding: 12, usePointStyle: true, font: { size: 11, family: 'Inter' } } },
                    tooltip: { callbacks: { label: ctx => `${ctx.label}: ${currency(ctx.raw)}` }, backgroundColor: '#1e293b', cornerRadius: 8 }
                }
            }
        });
    }, 100);
}

function filterTransactions(query) {
    const rows = document.querySelectorAll('#tx-table tbody tr');
    const q = query.toLowerCase();
    rows.forEach(row => {
        row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
}

async function deleteReport(id) {
    if (!confirm('Really delete report?')) return;
    try {
        await api('DELETE', `/reports/${id}`);
        loadReports();
        loadDashboard();
    } catch (e) { alert('Deletion failed: ' + e.message); }
}

// ─── Upload ─────────────────────────────────
async function loadFiles() {
    try {
        const files = await api('GET', '/files');
        const container = document.getElementById('file-list');
        if (!files.length) { container.innerHTML = '<div class="empty-state-small"><p>No files available</p></div>'; return; }
        container.innerHTML = files.map(f => `
            <div class="file-item">
                <div class="file-info">
                    <div class="file-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg></div>
                    <div><div class="file-name">${f.name}</div><div class="file-meta">${fileSize(f.size)} · ${shortDate(f.modified)}</div></div>
                </div>
                <div class="file-actions">
                    ${f.is_csv ? '<span style="font-size:0.7rem;color:var(--accent);font-weight:600;padding:0.2rem 0.5rem;background:rgba(16,185,129,0.1);border-radius:12px;">CSV</span>' : ''}
                    <button class="btn btn-sm btn-danger" onclick="deleteFile('${f.name}')">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                    </button>
                </div>
            </div>
        `).join('');
    } catch (e) { console.error('Loading files failed:', e); }
}

async function uploadFiles(fileList) {
    const prog = document.getElementById('upload-progress');
    const fill = document.getElementById('upload-progress-fill');
    const text = document.getElementById('upload-progress-text');
    prog.style.display = 'flex';

    for (let i = 0; i < fileList.length; i++) {
        const file = fileList[i];
        text.textContent = `Uploading ${file.name}... (${i + 1}/${fileList.length})`;
        fill.style.width = `${((i) / fileList.length) * 100}%`;

        const fd = new FormData();
        fd.append('file', file);
        try {
            await api('POST', '/upload', fd);
        } catch (e) { alert(`Error uploading ${file.name}: ${e.message}`); }
    }

    fill.style.width = '100%';
    text.textContent = 'All files uploaded!';
    setTimeout(() => { prog.style.display = 'none'; fill.style.width = '0%'; }, 2000);
    loadFiles();
}

async function deleteFile(name) {
    if (!confirm(`Really delete file "${name}"?`)) return;
    try { await api('DELETE', `/files/${name}`); loadFiles(); }
    catch (e) { alert('Deletion failed: ' + e.message); }
}

// ─── Scan ───────────────────────────────────
async function startScan() {
    try {
        await api('POST', '/scan');
        showScanOverlay(true);
        startScanPolling();
    } catch (e) { alert('Scan failed: ' + e.message); }
}

function showScanOverlay(show) {
    document.getElementById('scan-overlay').style.display = show ? 'flex' : 'none';
    document.getElementById('btn-scan').disabled = show;
}

function startScanPolling() {
    if (scanPolling) clearInterval(scanPolling);
    scanPolling = setInterval(async () => {
        try {
            const status = await api('GET', '/status');
            document.getElementById('scan-modal-message').textContent = status.message;
            document.getElementById('scan-progress-fill').style.width = status.progress + '%';
            document.getElementById('scan-current-file').textContent = status.current_file ? `File: ${status.current_file}` : '';

            // Mini-Status in Sidebar
            const mini = document.getElementById('scan-status-mini');
            if (status.running) {
                mini.style.display = 'flex';
                document.getElementById('scan-progress-mini').style.width = status.progress + '%';
                document.getElementById('scan-status-text-mini').textContent = status.message;
            } else {
                mini.style.display = 'none';
            }

            if (!status.running) {
                clearInterval(scanPolling);
                scanPolling = null;
                document.getElementById('scan-modal-title').textContent = 'Done!';

                if (status.errors?.length) {
                    document.getElementById('scan-modal-message').textContent = `Completed with ${status.errors.length} error(s)`;
                }

                setTimeout(() => {
                    showScanOverlay(false);
                    loadDashboard();
                    loadReports();
                }, 1500);
            }
        } catch (e) { console.error('Status polling error:', e); }
    }, 1500);
}

// ─── Health Check ───────────────────────────
async function checkHealth() {
    const el = document.getElementById('api-status');
    try {
        const h = await api('GET', '/health');
        const dot = el.querySelector('.status-dot');
        if (h.api_key_set) {
            dot.className = 'status-dot online';
            el.querySelector('span').textContent = 'API connected';
        } else {
            dot.className = 'status-dot offline';
            el.querySelector('span').textContent = 'API Key missing!';
        }
    } catch (e) {
        const dot = el.querySelector('.status-dot');
        dot.className = 'status-dot offline';
        el.querySelector('span').textContent = 'Connection error';
    }
}

// ─── Init ───────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    // Navigation
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', e => {
            e.preventDefault();
            showView(item.dataset.view);
        });
    });

    // Back Button
    document.getElementById('btn-back-reports').addEventListener('click', () => showView('reports'));

    // Scan Button
    document.getElementById('btn-scan').addEventListener('click', startScan);

    // Refresh Files
    document.getElementById('btn-refresh-files').addEventListener('click', loadFiles);

    // Upload: Drag & Drop
    const uploadArea = document.getElementById('upload-area');
    const fileInput = document.getElementById('file-input');

    uploadArea.addEventListener('click', () => fileInput.click());
    uploadArea.addEventListener('dragover', e => { e.preventDefault(); uploadArea.classList.add('dragover'); });
    uploadArea.addEventListener('dragleave', () => uploadArea.classList.remove('dragover'));
    uploadArea.addEventListener('drop', e => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        if (e.dataTransfer.files.length) uploadFiles(e.dataTransfer.files);
    });
    fileInput.addEventListener('change', () => { if (fileInput.files.length) uploadFiles(fileInput.files); fileInput.value = ''; });

    // Initial load
    checkHealth();
    showView('dashboard');
});
