// API Base URL
const API_BASE = window.location.origin;

// State
let dashboardData = null;
let additionalDebtContribution = 0;
let debtChart = null;

// Get auth headers
function getAuthHeaders() {
    const token = localStorage.getItem('auth_token');
    return {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
    };
}

// Authenticated fetch wrapper
async function authFetch(url, options = {}) {
    const token = localStorage.getItem('auth_token');
    
    if (!token) {
        window.location.href = '/';
        throw new Error('No auth token');
    }
    
    const defaultOptions = {
        headers: {
            'Authorization': `Bearer ${token}`
        }
    };
    
    // Merge headers
    if (options.headers) {
        options.headers = { ...defaultOptions.headers, ...options.headers };
    } else {
        options.headers = defaultOptions.headers;
    }
    
    // If body is an object and not FormData, stringify it and set Content-Type
    if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
        options.body = JSON.stringify(options.body);
        options.headers['Content-Type'] = 'application/json';
    }
    
    const response = await fetch(url, options);
    
    // If unauthorized, redirect to login
    if (response.status === 401) {
        console.log('Received 401 Unauthorized, redirecting to login');
        localStorage.removeItem('auth_token');
        localStorage.removeItem('user');
        window.location.href = '/';
        throw new Error('Unauthorized');
    }
    
    return response;
}

// Logout function
function logout() {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('user');
    window.location.href = '/';
}

// Display user info
function displayUserInfo() {
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const userInfoEl = document.getElementById('user-info');
    if (userInfoEl && user.email) {
        userInfoEl.textContent = `👤 ${user.full_name || user.username || user.email}`;
    }
}

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    displayUserInfo();
    loadDashboard();
    // Refresh data every 60 seconds
    setInterval(loadDashboard, 60000);
});

// Tab Management
function showTab(tabId) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelectorAll('.tab-button').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Show selected tab
    document.getElementById(tabId).classList.add('active');
    if (event && event.target) {
        event.target.classList.add('active');
    } else {
        // Find the button that matches this tab
        const buttons = document.querySelectorAll('.tab-button');
        buttons.forEach(btn => {
            if (btn.getAttribute('onclick') && btn.getAttribute('onclick').includes(tabId)) {
                btn.classList.add('active');
            }
        });
    }
    
    // Load data for specific tabs
    if (tabId === 'statements-tab') {
        loadStatements();
    } else if (tabId === 'projections-tab') {
        loadIncomeProjection();
        loadPayoffScenario();
    }
}

// Load Dashboard Data
async function loadDashboard() {
    try {
        const response = await authFetch(`${API_BASE}/dashboard/summary`);
        dashboardData = await response.json();
        
        updateSummaryCards();
        updateCashFlow();
        loadAssets();
        loadDebts();
        loadExpenses();
        loadInvestments();
        loadIncome();
        loadValueChanges();
        
        // Calculate debt payoff projections with default (0) additional payment
        recalculateDebtPayoff();
    } catch (error) {
        console.error('Error loading dashboard:', error);
    }
}

// Update Summary Cards
function updateSummaryCards() {
    if (!dashboardData) return;
    
    const { net_worth, cash_flow } = dashboardData;
    
    document.getElementById('netWorth').textContent = formatCurrency(net_worth.net_worth);
    document.getElementById('totalAssets').textContent = formatCurrency(net_worth.total_assets);
    document.getElementById('totalLiabilities').textContent = formatCurrency(net_worth.total_liabilities);
    document.getElementById('totalInvestments').textContent = formatCurrency(net_worth.total_investments);
    
    // Update breakdowns
    document.getElementById('assetsBreakdown').textContent = 
        `Equity: ${formatCurrency(net_worth.total_equity)}`;
}

// Update Cash Flow
function updateCashFlow() {
    if (!dashboardData) return;
    
    const { cash_flow } = dashboardData;
    
    document.getElementById('monthlyIncome').textContent = formatCurrency(cash_flow.total_monthly_income);
    document.getElementById('monthlyExpenses').textContent = formatCurrency(cash_flow.total_monthly_expenses);
    document.getElementById('monthlyDebtPayments').textContent = formatCurrency(cash_flow.total_monthly_debt_payments + additionalDebtContribution);
    
    // Adjust net cash flow to include additional debt contribution
    const adjustedCashFlow = cash_flow.monthly_cash_flow - additionalDebtContribution;
    const netCashFlowElem = document.getElementById('netCashFlow');
    netCashFlowElem.textContent = formatCurrency(adjustedCashFlow);
    netCashFlowElem.className = 'value ' + (adjustedCashFlow >= 0 ? 'positive' : 'negative');
}

// Format additional contribution input on blur
function formatAdditionalContribution(input) {
    const value = parseFloat(input.value.replace(/[^0-9.]/g, '')) || 0;
    input.value = value.toFixed(0); // Show as whole number
}

// Update additional debt contribution
function updateAdditionalContribution(amount) {
    additionalDebtContribution = amount;
    updateCashFlow();
    // Recalculate debt payoff with additional contribution
    recalculateDebtPayoff();
}

// Recalculate debt payoff with additional contribution using proper avalanche method
async function recalculateDebtPayoff() {
    if (!dashboardData || !dashboardData.debts) return;
    
    const debts = dashboardData.debts;
    
    if (debts.length === 0) {
        document.getElementById('debtFreeDate').textContent = 'No debts';
        document.getElementById('debtFreeDateNoMortgage').textContent = 'No debts';
        document.getElementById('debtFreeDateNoMortgageNoCar').textContent = 'No debts';
        return;
    }
    
    // Calculate debt-free dates for different scenarios
    const allDebtsResult = calculateAvalanchePayoff(debts, additionalDebtContribution, []);
    const noMortgageResult = calculateAvalanchePayoff(debts, additionalDebtContribution, ['mortgage']);
    const noMortgageNoCarResult = calculateAvalanchePayoff(debts, additionalDebtContribution, ['mortgage', 'auto_loan']);
    
    // Update all debt-free date displays
    updateDebtFreeDisplay('debtFreeDate', allDebtsResult);
    updateDebtFreeDisplay('debtFreeDateNoMortgage', noMortgageResult);
    updateDebtFreeDisplay('debtFreeDateNoMortgageNoCar', noMortgageNoCarResult);
    
    // Update total lifetime interest
    const lifetimeInterestElem = document.getElementById('totalLifetimeInterest');
    if (lifetimeInterestElem && allDebtsResult.totalInterestPaid) {
        lifetimeInterestElem.textContent = formatCurrency(allDebtsResult.totalInterestPaid);
    }
    
    // Generate and display debt projection graph
    generateDebtGraph(allDebtsResult);
}

function updateDebtFreeDisplay(elementId, result) {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    if (result.months > 0 && result.months < 600) {
        const debtFreeDate = new Date();
        debtFreeDate.setMonth(debtFreeDate.getMonth() + Math.ceil(result.months));
        element.textContent = debtFreeDate.toLocaleDateString() + 
            ` (${Math.ceil(result.months)} months / ${(result.months/12).toFixed(1)} years)`;
    } else if (result.months === 0) {
        element.textContent = 'No applicable debts';
    } else {
        element.textContent = 'Unable to calculate';
    }
}

function calculateAvalanchePayoff(debts, additionalPayment, excludeTypes) {
    // Filter debts based on exclusions
    let activeDebts = debts.filter(debt => !excludeTypes.includes(debt.liability_type));
    
    if (activeDebts.length === 0) {
        return { months: 0, timeline: [] };
    }
    
    // Create working copies sorted by interest rate (highest first)
    let debtList = activeDebts.map(debt => {
        let minPayment = debt.monthly_payment || 0;
        
        // If no payment specified, calculate as interest + 2% of balance
        if (minPayment === 0 || minPayment === null) {
            const dailyRate = debt.interest_rate / 365 / 100;
            // Calculate monthly interest (30 days of daily compounding)
            let tempBalance = debt.current_balance;
            for (let day = 0; day < 30; day++) {
                tempBalance += tempBalance * dailyRate;
            }
            const monthlyInterest = tempBalance - debt.current_balance;
            
            // Minimum payment = monthly interest + 2% of current balance
            minPayment = monthlyInterest + (debt.current_balance * 0.02);
            minPayment = Math.max(minPayment, 25); // At least $25
        }
        
        return {
            id: debt.liability_id,
            name: debt.name,
            balance: debt.current_balance,
            rate: debt.interest_rate,
            minPayment: minPayment,
            type: debt.liability_type,
            hasFixedPayment: debt.monthly_payment > 0 // Track if payment is fixed or dynamic
        };
    }).sort((a, b) => b.rate - a.rate);
    
    let months = 0;
    let extraPayment = additionalPayment || 0;
    const timeline = [];
    const maxMonths = 600;
    
    // Check if any debt will never be paid off (payment doesn't cover interest)
    for (let debt of debtList) {
        if (debt.minPayment > 0) {
            const dailyRate = debt.rate / 365 / 100;
            const monthlyInterestFactor = Math.pow(1 + dailyRate, 30) - 1;
            const monthlyInterest = debt.balance * monthlyInterestFactor;
            
            // If minimum payment doesn't cover interest and there's no extra payment on this debt
            if (debt.minPayment < monthlyInterest && extraPayment === 0) {
                // This debt will never be paid off - return max months
                return { months: maxMonths, timeline: [] };
            }
        }
    }
    
    let totalInterestPaid = 0;
    let priorityChanges = []; // Track when priority debt changes
    let currentPriorityDebt = null;
    
    while (debtList.some(d => d.balance > 0.01) && months < maxMonths) {
        months++;
        let monthSnapshot = { month: months, debts: {}, interestPaid: {}, totalInterestThisMonth: 0 };
        
        // Track interest accrued this month for each debt
        debtList.forEach(debt => {
            if (debt.balance > 0.01) {
                const balanceBefore = debt.balance;
                const dailyRate = debt.rate / 365 / 100;
                // Compound for 30 days
                for (let day = 0; day < 30; day++) {
                    debt.balance += debt.balance * dailyRate;
                }
                const interestAccrued = debt.balance - balanceBefore;
                monthSnapshot.interestPaid[debt.name] = interestAccrued;
                monthSnapshot.totalInterestThisMonth += interestAccrued;
                totalInterestPaid += interestAccrued;
            }
        });
        
        // Recalculate minimum payments for debts without fixed payments
        debtList.forEach(debt => {
            if (debt.balance > 0.01 && !debt.hasFixedPayment) {
                // Recalculate: interest for next month + 2% of current balance
                const dailyRate = debt.rate / 365 / 100;
                let tempBalance = debt.balance;
                for (let day = 0; day < 30; day++) {
                    tempBalance += tempBalance * dailyRate;
                }
                const nextMonthInterest = tempBalance - debt.balance;
                debt.minPayment = Math.max(nextMonthInterest + (debt.balance * 0.02), 25);
            }
        });
        
        // Make minimum payments on all debts
        debtList.forEach(debt => {
            if (debt.balance > 0.01) {
                const payment = Math.min(debt.minPayment, debt.balance);
                debt.balance -= payment;
            }
        });
        
        // Apply extra payment to highest interest debt with balance
        let remainingExtra = extraPayment;
        let priorityDebtThisMonth = null;
        
        for (let debt of debtList) {
            if (debt.balance > 0.01 && remainingExtra > 0) {
                priorityDebtThisMonth = debt.name;
                
                // Track priority changes
                if (currentPriorityDebt !== debt.name) {
                    if (currentPriorityDebt !== null) {
                        // Priority changed - record the change
                        priorityChanges.push({
                            month: months,
                            from: currentPriorityDebt,
                            to: debt.name
                        });
                    }
                    currentPriorityDebt = debt.name;
                }
                
                const extraApplied = Math.min(remainingExtra, debt.balance);
                debt.balance -= extraApplied;
                remainingExtra -= extraApplied;
                
                // If this debt is paid off, cascade its minimum payment to extra
                if (debt.balance <= 0.01) {
                    extraPayment += debt.minPayment;
                    currentPriorityDebt = null; // Will change to next debt
                }
                break; // Only apply to highest priority debt
            }
        }
        
        monthSnapshot.priorityDebt = priorityDebtThisMonth;
        
        // Record snapshot for graph (every 3 months for better resolution)
        if (months % 3 === 0 || months === 1) {
            debtList.forEach(debt => {
                monthSnapshot.debts[debt.name] = Math.max(0, debt.balance);
            });
            timeline.push(monthSnapshot);
        }
    }
    
    // Final snapshot
    let finalSnapshot = { month: months, debts: {}, interestPaid: {}, totalInterestThisMonth: 0, priorityDebt: null };
    debtList.forEach(debt => {
        finalSnapshot.debts[debt.name] = 0;
        finalSnapshot.interestPaid[debt.name] = 0;
    });
    timeline.push(finalSnapshot);
    
    return { months, timeline, priorityChanges, totalInterestPaid };
}

function generateDebtGraph(result) {
    if (!result || !result.timeline || result.timeline.length === 0) return;
    
    const timeline = result.timeline;
    const priorityChanges = result.priorityChanges || [];
    
    const canvas = document.getElementById('debtProjectionChart');
    if (!canvas) return;
    
    // Destroy existing chart if it exists
    if (debtChart) {
        debtChart.destroy();
    }
    
    // Get all unique debt names and assign colors
    const debtNames = new Set();
    timeline.forEach(snapshot => {
        if (snapshot.priorityDebt) {
            debtNames.add(snapshot.priorityDebt);
        }
    });
    
    const debtColors = {};
    const colorPalette = [
        'rgb(239, 68, 68)',   // red
        'rgb(245, 158, 11)',  // orange
        'rgb(234, 179, 8)',   // yellow
        'rgb(34, 197, 94)',   // green
        'rgb(59, 130, 246)',  // blue
        'rgb(168, 85, 247)',  // purple
        'rgb(236, 72, 153)'   // pink
    ];
    
    Array.from(debtNames).forEach((name, index) => {
        debtColors[name] = colorPalette[index % colorPalette.length];
    });
    
    const datasets = [];
    
    // Calculate total debt balance for each month
    const totalDebtData = timeline.map(snapshot => {
        const totalBalance = Object.values(snapshot.debts).reduce((sum, balance) => sum + balance, 0);
        return {
            x: snapshot.month,
            y: totalBalance
        };
    });
    
    // Calculate monthly interest (not cumulative)
    const monthlyInterestData = timeline.map(snapshot => ({
        x: snapshot.month,
        y: snapshot.totalInterestThisMonth || 0
    }));
    
    // Total debt balance (black line with fill)
    datasets.push({
        label: 'Total Debt Balance',
        data: totalDebtData,
        borderColor: '#000000',
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
        borderWidth: 3,
        fill: true,
        tension: 0.4,
        order: 1
    });
    
    // Monthly interest (red line)
    datasets.push({
        label: 'Monthly Interest Cost',
        data: monthlyInterestData,
        borderColor: 'rgb(220, 38, 38)',
        backgroundColor: 'rgba(220, 38, 38, 0.1)',
        borderWidth: 2,
        fill: false,
        tension: 0.4,
        order: 2,
        yAxisID: 'y2'
    });
    
    // Create the chart
    const ctx = canvas.getContext('2d');
    
    // Custom plugin for priority debt indicators at bottom
    const priorityLinesPlugin = {
        id: 'priorityLines',
        afterDraw: (chart) => {
            const ctx = chart.ctx;
            const xAxis = chart.scales.x;
            const yAxis = chart.scales.y;
            
            // Draw colored regions at bottom showing which debt is prioritized
            let lastPriorityDebt = null;
            let regionStart = 0;
            
            timeline.forEach((snapshot, index) => {
                const currentPriority = snapshot.priorityDebt;
                
                // If priority changed or last snapshot
                if (currentPriority !== lastPriorityDebt || index === timeline.length - 1) {
                    // Draw the previous region
                    if (lastPriorityDebt && regionStart < snapshot.month) {
                        const x1 = xAxis.getPixelForValue(regionStart);
                        const x2 = xAxis.getPixelForValue(snapshot.month);
                        const color = debtColors[lastPriorityDebt] || 'rgb(148, 163, 184)';
                        
                        ctx.save();
                        ctx.fillStyle = color.replace('rgb', 'rgba').replace(')', ', 0.3)');
                        ctx.fillRect(x1, yAxis.bottom + 10, x2 - x1, 20);
                        
                        // Add label in the middle of the region
                        const midX = (x1 + x2) / 2;
                        ctx.fillStyle = color;
                        ctx.font = 'bold 11px sans-serif';
                        ctx.textAlign = 'center';
                        ctx.fillText(lastPriorityDebt, midX, yAxis.bottom + 24);
                        ctx.restore();
                    }
                    
                    // Start new region
                    regionStart = snapshot.month;
                    lastPriorityDebt = currentPriority;
                }
            });
            
            // Draw vertical lines at priority changes
            priorityChanges.forEach(change => {
                const x = xAxis.getPixelForValue(change.month);
                const color = debtColors[change.to] || 'rgb(251, 191, 36)';
                
                ctx.save();
                ctx.strokeStyle = color.replace('rgb', 'rgba').replace(')', ', 0.7)');
                ctx.lineWidth = 2;
                ctx.setLineDash([5, 5]);
                ctx.beginPath();
                ctx.moveTo(x, yAxis.top);
                ctx.lineTo(x, yAxis.bottom + 30);
                ctx.stroke();
                ctx.restore();
            });
        }
    };
    
    debtChart = new Chart(ctx, {
        type: 'line',
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            layout: {
                padding: {
                    bottom: 25  // Add padding for priority indicators
                }
            },
            interaction: {
                mode: 'index',
                intersect: false
            },
            plugins: {
                title: {
                    display: true,
                    text: `Total Interest Over Lifetime: $${(result.totalInterestPaid || 0).toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`,
                    color: 'rgb(220, 38, 38)',
                    font: { size: 14, weight: 'bold' }
                },
                legend: {
                    display: true,
                    position: 'bottom',
                    labels: {
                        color: '#f1f5f9',
                        padding: 15,
                        font: { size: 12 }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const value = context.parsed.y;
                            return context.dataset.label + ': $' + value.toLocaleString('en-US', {
                                minimumFractionDigits: 0,
                                maximumFractionDigits: 0
                            });
                        },
                        afterLabel: function(context) {
                            const snapshot = timeline[Math.floor(context.dataIndex)];
                            if (snapshot && snapshot.priorityDebt) {
                                return `Priority: ${snapshot.priorityDebt}`;
                            }
                            return '';
                        },
                        title: function(context) {
                            const months = context[0].parsed.x;
                            const years = (months / 12).toFixed(1);
                            return `Month ${months} (${years} years)`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    type: 'linear',
                    title: {
                        display: true,
                        text: 'Months (Colored bars below show which debt is being prioritized)',
                        color: '#f1f5f9'
                    },
                    ticks: {
                        color: '#94a3b8'
                    },
                    grid: {
                        color: '#334155'
                    }
                },
                y: {
                    type: 'linear',
                    position: 'left',
                    title: {
                        display: true,
                        text: 'Total Debt Balance ($)',
                        color: '#f1f5f9'
                    },
                    ticks: {
                        color: '#94a3b8',
                        callback: function(value) {
                            return '$' + (value / 1000).toFixed(0) + 'k';
                        }
                    },
                    grid: {
                        color: '#334155'
                    }
                },
                y2: {
                    type: 'linear',
                    position: 'right',
                    title: {
                        display: true,
                        text: 'Monthly Interest ($)',
                        color: 'rgb(220, 38, 38)'
                    },
                    ticks: {
                        color: 'rgb(220, 38, 38)',
                        callback: function(value) {
                            return '$' + value.toFixed(0);
                        }
                    },
                    grid: {
                        display: false
                    }
                }
            }
        },
        plugins: [priorityLinesPlugin]
    });
    
    // Generate color legend below the graph
    generateDebtColorLegend(debtColors);
}

function generateDebtColorLegend(debtColors) {
    const legendContainer = document.getElementById('debtColorLegend');
    if (!legendContainer) return;
    
    const debtNames = Object.keys(debtColors);
    if (debtNames.length === 0) {
        legendContainer.innerHTML = '';
        return;
    }
    
    legendContainer.innerHTML = `
        <div style="text-align: center;">
            <h4 style="margin-bottom: 1rem; color: var(--text-secondary); font-size: 0.9rem; font-weight: 600;">
                Priority Debt Colors
            </h4>
            <div style="display: flex; flex-wrap: wrap; gap: 1rem; justify-content: center;">
                ${debtNames.map(name => `
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <div style="width: 20px; height: 20px; background: ${debtColors[name]}; border-radius: 4px; border: 2px solid ${debtColors[name].replace('rgb', 'rgba').replace(')', ', 0.5)')}"></div>
                        <span style="font-size: 0.9rem; color: var(--text-primary);">${name}</span>
                    </div>
                `).join('')}
            </div>
        </div>
    `;
}

// Load Assets
async function loadAssets() {
    try {
        const response = await authFetch(`${API_BASE}/assets/`);
        const assets = await response.json();
        
        const container = document.getElementById('assetsList');
        container.innerHTML = '';
        
        assets.forEach(asset => {
            const card = createAssetCard(asset);
            container.appendChild(card);
        });
    } catch (error) {
        console.error('Error loading assets:', error);
    }
}

function createAssetCard(asset) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    const appreciation = asset.current_value - asset.purchase_price;
    const appreciationPercent = ((appreciation / asset.purchase_price) * 100).toFixed(2);
    
    // Determine available live data sources based on asset type
    let liveDataOptions = '<option value="none">None (Manual)</option>';
    if (asset.asset_type === 'house' && asset.address) {
        liveDataOptions += '<option value="homeharvest">HomeHarvest (Realtor.com)</option>';
    }
    if (asset.asset_type === 'car' && asset.year && asset.make && asset.model) {
        liveDataOptions += '<option value="kbb">KBB / Web Scraping</option>';
    }
    if (asset.asset_type === 'other' && asset.ebay_search_term) {
        liveDataOptions += '<option value="ebay">eBay Market Data</option>';
    }
    
    const currentSource = asset.live_data_source || 'none';
    const autoUpdateChecked = asset.auto_update_enabled ? 'checked' : '';
    
    card.innerHTML = `
        <div class="item-info">
            <h3>${asset.name}</h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Type</span>
                    <span class="value">${asset.asset_type}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Purchase Price</span>
                    <span class="value">${formatCurrency(asset.purchase_price)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Current Value</span>
                    <span class="value">${formatCurrency(asset.current_value)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Change</span>
                    <span class="value ${appreciation >= 0 ? 'positive' : 'negative'}">
                        ${formatCurrency(appreciation)} (${appreciationPercent}%)
                    </span>
                </div>
                <div class="item-detail live-data-control">
                    <span class="label">Live Data Source</span>
                    <select class="live-data-select" onchange="updateLiveDataSource(${asset.id}, this.value)">
                        ${liveDataOptions.split('<option').map(opt => {
                            if (!opt) return '';
                            const value = opt.match(/value="([^"]*)"/)?.[1];
                            const selected = value === currentSource ? 'selected' : '';
                            return '<option ' + selected + opt;
                        }).join('')}
                    </select>
                </div>
                <div class="item-detail">
                    <label class="auto-update-label">
                        <input type="checkbox" ${autoUpdateChecked} 
                               onchange="toggleAutoUpdate(${asset.id}, this.checked)">
                        <span class="label">Auto-Update Daily</span>
                    </label>
                </div>
            </div>
        </div>
        <div class="item-actions">
            <button class="btn-secondary" onclick="refreshAsset(${asset.id})">🔄 Refresh Value</button>
            <button class="btn-primary" onclick="editAsset(${asset.id})">✏️ Edit</button>
            <button class="btn-danger" onclick="deleteAsset(${asset.id})">Delete</button>
        </div>
    `;
    
    return card;
}

// Load Debts
async function loadDebts() {
    try {
        const response = await authFetch(`${API_BASE}/dashboard/debts/prioritized`);
        const debts = await response.json();
        
        const container = document.getElementById('debtsList');
        container.innerHTML = '';
        
        let totalDailyInterest = 0;
        
        debts.forEach((debtItem, index) => {
            const debt = debtItem.debt;
            totalDailyInterest += debt.daily_interest;
            
            const card = createDebtCard(debt, index + 1, debtItem);
            container.appendChild(card);
        });
        
        document.getElementById('totalDailyInterest').textContent = 
            formatCurrency(totalDailyInterest) + '/day (' + formatCurrency(totalDailyInterest * 365) + '/year)';
        
        // Recalculate debt payoff with any additional contribution
        recalculateDebtPayoff();
    } catch (error) {
        console.error('Error loading debts:', error);
    }
}

function createDebtCard(debt, priority, debtItem) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    const priorityClass = priority <= 1 ? 'priority-1' : priority <= 3 ? 'priority-2' : 'priority-3';
    
    // Calculate minimum payment if not set (interest + 2% of balance)
    let displayPayment = debt.monthly_payment;
    let paymentLabel = 'Monthly Payment';
    
    if (!displayPayment || displayPayment === 0) {
        const dailyRate = debt.interest_rate / 365 / 100;
        let tempBalance = debt.current_balance;
        for (let day = 0; day < 30; day++) {
            tempBalance += tempBalance * dailyRate;
        }
        const monthlyInterest = tempBalance - debt.current_balance;
        displayPayment = Math.max(monthlyInterest + (debt.current_balance * 0.02), 25);
        paymentLabel = 'Est. Min. Payment';
    }
    
    card.innerHTML = `
        <div class="item-info">
            <h3>
                <span class="priority-badge ${priorityClass}">Priority ${priority}</span>
                ${debt.name}
            </h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Balance</span>
                    <span class="value negative">${formatCurrency(debt.current_balance)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Interest Rate</span>
                    <span class="value">${debt.interest_rate.toFixed(2)}%</span>
                </div>
                <div class="item-detail">
                    <span class="label">Daily Interest</span>
                    <span class="value negative">${formatCurrency(debt.daily_interest)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Annual Interest Cost</span>
                    <span class="value negative">${formatCurrency(debtItem.annual_interest_cost)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">${paymentLabel}</span>
                    <span class="value">${formatCurrency(displayPayment)}</span>
                </div>
                ${debt.months_to_payoff ? `
                <div class="item-detail">
                    <span class="label">Payoff Time</span>
                    <span class="value">${(debt.months_to_payoff / 12).toFixed(1)} years</span>
                </div>
                ` : ''}
                ${debt.equity !== null ? `
                <div class="item-detail">
                    <span class="label">Equity</span>
                    <span class="value ${debt.equity >= 0 ? 'positive' : 'negative'}">
                        ${formatCurrency(debt.equity)}
                    </span>
                </div>
                ` : ''}
            </div>
            <div class="text-secondary" style="margin-top: 0.5rem; font-size: 0.85rem;">
                ${debtItem.recommendation}
            </div>
        </div>
        <div class="item-actions">
            <button class="btn-secondary" onclick="recordPayment(${debt.liability_id})">Record Payment</button>
            <button class="btn-primary" onclick="editDebt(${debt.liability_id})">✏️ Edit</button>
            <button class="btn-danger" onclick="deleteDebt(${debt.liability_id})">Delete</button>
        </div>
    `;
    
    return card;
}

// Load Expenses
async function loadExpenses() {
    try {
        const response = await authFetch(`${API_BASE}/expenses/`);
        const expenses = await response.json();
        
        const container = document.getElementById('expensesList');
        container.innerHTML = '';
        
        expenses.forEach(expense => {
            const card = createExpenseCard(expense);
            container.appendChild(card);
        });
    } catch (error) {
        console.error('Error loading expenses:', error);
    }
}

function createExpenseCard(expense) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    card.innerHTML = `
        <div class="item-info">
            <h3>${expense.name}</h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Category</span>
                    <span class="value">${expense.category || 'N/A'}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Amount</span>
                    <span class="value negative">${formatCurrency(expense.amount)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Frequency</span>
                    <span class="value">${expense.frequency}</span>
                </div>
            </div>
        </div>
        <div class="item-actions">
            <button class="btn-danger" onclick="deleteExpense(${expense.id})">Delete</button>
        </div>
    `;
    
    return card;
}

// Load Investments
async function loadInvestments() {
    try {
        const response = await authFetch(`${API_BASE}/investments/`);
        const investments = await response.json();
        
        const container = document.getElementById('investmentsList');
        container.innerHTML = '';
        
        investments.forEach(investment => {
            const card = createInvestmentCard(investment);
            container.appendChild(card);
        });
    } catch (error) {
        console.error('Error loading investments:', error);
    }
}

function createInvestmentCard(investment) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    const gain = investment.current_value - (investment.purchase_price * investment.quantity);
    const gainPercent = ((gain / (investment.purchase_price * investment.quantity)) * 100).toFixed(2);
    
    card.innerHTML = `
        <div class="item-info">
            <h3>${investment.name} ${investment.ticker_symbol ? `(${investment.ticker_symbol})` : ''}</h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Quantity</span>
                    <span class="value">${investment.quantity}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Purchase Price</span>
                    <span class="value">${formatCurrency(investment.purchase_price)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Current Price</span>
                    <span class="value">${formatCurrency(investment.current_price)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Total Value</span>
                    <span class="value">${formatCurrency(investment.current_value)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Gain/Loss</span>
                    <span class="value ${gain >= 0 ? 'positive' : 'negative'}">
                        ${formatCurrency(gain)} (${gainPercent}%)
                    </span>
                </div>
            </div>
        </div>
        <div class="item-actions">
            <button class="btn-secondary" onclick="refreshInvestment(${investment.id})">🔄 Refresh</button>
            <button class="btn-danger" onclick="deleteInvestment(${investment.id})">Delete</button>
        </div>
    `;
    
    return card;
}

// Load Income
async function loadIncome() {
    try {
        const response = await authFetch(`${API_BASE}/income/`);
        const incomes = await response.json();
        
        const container = document.getElementById('incomeList');
        container.innerHTML = '';
        
        incomes.forEach(income => {
            const card = createIncomeCard(income);
            container.appendChild(card);
        });
    } catch (error) {
        console.error('Error loading income:', error);
    }
}

function createIncomeCard(income) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    const growthTypeDisplay = income.growth_type || 'fixed';
    const endDateDisplay = income.expected_end_date ? new Date(income.expected_end_date).toLocaleDateString() : 'None';
    
    card.innerHTML = `
        <div class="item-info">
            <h3>${income.name}</h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Amount</span>
                    <span class="value positive">${formatCurrency(income.amount)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Frequency</span>
                    <span class="value">${income.frequency}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Growth Type</span>
                    <span class="value">${growthTypeDisplay}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Annual Raise %</span>
                    <span class="value">${income.annual_raise_percentage || 0}%</span>
                </div>
                <div class="item-detail">
                    <span class="label">End Date</span>
                    <span class="value">${endDateDisplay}</span>
                </div>
            </div>
        </div>
        <div class="item-actions">
            <button class="btn-danger" onclick="deleteIncome(${income.id})">Delete</button>
        </div>
    `;
    
    return card;
}

// Load Value Changes (Depreciation and Appreciation)
async function loadValueChanges() {
    if (!dashboardData || !dashboardData.value_changes) return;
    
    const container = document.getElementById('depreciationList');
    container.innerHTML = '';
    
    dashboardData.value_changes.forEach(change => {
        const card = createValueChangeCard(change);
        container.appendChild(card);
    });
}

function createValueChangeCard(change) {
    const card = document.createElement('div');
    card.className = 'item-card';
    
    const isAppreciation = change.total_change >= 0;
    const changeClass = isAppreciation ? 'positive' : 'negative';
    const changeSign = isAppreciation ? '+' : '';
    
    card.innerHTML = `
        <div class="item-info">
            <h3>${change.asset_name}</h3>
            <div class="item-details">
                <div class="item-detail">
                    <span class="label">Purchase Price</span>
                    <span class="value">${formatCurrency(change.purchase_price)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Current Value</span>
                    <span class="value">${formatCurrency(change.current_value)}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Total Change</span>
                    <span class="value ${changeClass}">${changeSign}${formatCurrency(Math.abs(change.total_change))}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Change %</span>
                    <span class="value ${changeClass}">${changeSign}${change.change_percentage.toFixed(2)}%</span>
                </div>
                <div class="item-detail">
                    <span class="label">Daily Change</span>
                    <span class="value ${changeClass}">${changeSign}${formatCurrency(Math.abs(change.daily_change))}</span>
                </div>
                <div class="item-detail">
                    <span class="label">Annual Change</span>
                    <span class="value ${changeClass}">${changeSign}${formatCurrency(Math.abs(change.annual_change_amount))}</span>
                </div>
            </div>
        </div>
    `;
    
    return card;
}

// Live Data Source Management
async function updateLiveDataSource(assetId, source) {
    try {
        const response = await authFetch(`${API_BASE}/assets/${assetId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ live_data_source: source })
        });
        
        if (response.ok) {
            console.log(`Updated live data source for asset ${assetId} to ${source}`);
            // Optionally refresh the asset value if a source was selected
            if (source !== 'none' && source !== 'manual') {
                const shouldRefresh = confirm('Would you like to refresh the value now using the new data source?');
                if (shouldRefresh) {
                    await refreshAsset(assetId);
                }
            }
        } else {
            alert('Error updating live data source');
        }
    } catch (error) {
        console.error('Error updating live data source:', error);
        alert('Error updating live data source');
    }
}

async function toggleAutoUpdate(assetId, enabled) {
    try {
        const response = await authFetch(`${API_BASE}/assets/${assetId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ auto_update_enabled: enabled })
        });
        
        if (response.ok) {
            console.log(`Auto-update ${enabled ? 'enabled' : 'disabled'} for asset ${assetId}`);
            const message = enabled 
                ? 'Auto-update enabled! This asset will be updated daily at 8 AM.' 
                : 'Auto-update disabled.';
            
            // Show a subtle notification
            showNotification(message, 'success');
        } else {
            alert('Error updating auto-update setting');
        }
    } catch (error) {
        console.error('Error toggling auto-update:', error);
        alert('Error updating auto-update setting');
    }
}

function showNotification(message, type = 'info') {
    // Create a simple notification
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 1rem 1.5rem;
        background: ${type === 'success' ? '#10b981' : '#3b82f6'};
        color: white;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        z-index: 10000;
        animation: slideIn 0.3s ease-out;
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// Action Functions
async function refreshAsset(id) {
    try {
        showNotification('Refreshing asset value...', 'info');
        const response = await authFetch(`${API_BASE}/assets/${id}/refresh`, { method: 'POST' });
        
        if (response.ok) {
            const data = await response.json();
            showNotification(data.message || 'Asset value refreshed!', 'success');
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Could not refresh asset value'));
        }
    } catch (error) {
        console.error('Error refreshing asset:', error);
        alert('Error refreshing asset value: ' + error.message);
    }
}

async function editAsset(id) {
    try {
        // Fetch the current asset data
        const response = await authFetch(`${API_BASE}/assets/${id}`);
        const asset = await response.json();
        
        // Create and show edit modal
        const modal = createModal('Edit Asset', `
            <form id="editAssetForm" onsubmit="submitEditAsset(event, ${id})">
                <div class="form-group">
                    <label>Asset Name *</label>
                    <input type="text" name="name" value="${asset.name}" required>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Purchase Price *</label>
                        <input type="number" name="purchase_price" step="0.01" value="${asset.purchase_price}" required>
                    </div>
                    
                    <div class="form-group">
                        <label>Current Value *</label>
                        <input type="number" name="current_value" step="0.01" value="${asset.current_value}" required>
                    </div>
                </div>
                
                <div class="form-group">
                    <label>Purchase Date *</label>
                    <input type="date" name="purchase_date" value="${asset.purchase_date.split('T')[0]}" required>
                </div>
                
                ${asset.asset_type === 'house' ? `
                <div class="form-group">
                    <label>Address</label>
                    <input type="text" name="address" value="${asset.address || ''}" placeholder="123 Main St, City, State ZIP">
                    <small>Used for HomeHarvest property value lookups</small>
                </div>
                ` : ''}
                
                ${asset.asset_type === 'car' ? `
                <div class="form-row">
                    <div class="form-group">
                        <label>Year</label>
                        <input type="number" name="year" value="${asset.year || ''}" placeholder="2020">
                    </div>
                    <div class="form-group">
                        <label>Make</label>
                        <input type="text" name="make" value="${asset.make || ''}" placeholder="Toyota">
                    </div>
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label>Model</label>
                        <input type="text" name="model" value="${asset.model || ''}" placeholder="Camry">
                    </div>
                    <div class="form-group">
                        <label>Mileage</label>
                        <input type="number" name="mileage" value="${asset.mileage || ''}" placeholder="50000">
                    </div>
                </div>
                ` : ''}
                
                ${asset.asset_type === 'other' ? `
                <div class="form-group">
                    <label>eBay Search Term</label>
                    <input type="text" name="ebay_search_term" value="${asset.ebay_search_term || ''}" placeholder="e.g., Yamaha P-125 Digital Piano">
                    <small>Used for eBay market data lookups</small>
                </div>
                ` : ''}
                
                <div class="form-actions">
                    <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                    <button type="submit" class="btn-primary">Save Changes</button>
                </div>
            </form>
        `);
        
        document.body.appendChild(modal);
        modal.classList.add('active');
    } catch (error) {
        console.error('Error loading asset for edit:', error);
        alert('Error loading asset data');
    }
}

async function submitEditAsset(event, id) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const data = {
        name: formData.get('name'),
        purchase_price: parseFloat(formData.get('purchase_price')),
        current_value: parseFloat(formData.get('current_value')),
        purchase_date: new Date(formData.get('purchase_date')).toISOString()
    };
    
    // Add optional fields if present
    if (formData.get('address')) data.address = formData.get('address');
    if (formData.get('year')) data.year = parseInt(formData.get('year'));
    if (formData.get('make')) data.make = formData.get('make');
    if (formData.get('model')) data.model = formData.get('model');
    if (formData.get('mileage')) data.mileage = parseInt(formData.get('mileage'));
    if (formData.get('ebay_search_term')) data.ebay_search_term = formData.get('ebay_search_term');
    
    try {
        const response = await authFetch(`${API_BASE}/assets/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Asset updated successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Could not update asset'));
        }
    } catch (error) {
        console.error('Error updating asset:', error);
        alert('Error updating asset: ' + error.message);
    }
}

async function deleteAsset(id) {
    if (!confirm('Are you sure you want to delete this asset?')) return;
    
    try {
        await authFetch(`${API_BASE}/assets/${id}`, { method: 'DELETE' });
        loadDashboard();
    } catch (error) {
        console.error('Error deleting asset:', error);
    }
}

async function editDebt(id) {
    try {
        // Fetch the current debt data
        const response = await authFetch(`${API_BASE}/liabilities/${id}`);
        const debt = await response.json();
        
        // Create and show edit modal
        const modal = createModal('Edit Debt', `
            <form id="editDebtForm" onsubmit="submitEditDebt(event, ${id})">
                <div class="form-group">
                    <label>Debt Name *</label>
                    <input type="text" name="name" value="${debt.name}" required>
                </div>
                
                <div class="form-group">
                    <label>Debt Type *</label>
                    <select name="liability_type" required>
                        <option value="mortgage" ${debt.liability_type === 'mortgage' ? 'selected' : ''}>Mortgage</option>
                        <option value="auto_loan" ${debt.liability_type === 'auto_loan' ? 'selected' : ''}>Auto Loan</option>
                        <option value="personal_loan" ${debt.liability_type === 'personal_loan' ? 'selected' : ''}>Personal Loan</option>
                        <option value="credit_card" ${debt.liability_type === 'credit_card' ? 'selected' : ''}>Credit Card</option>
                        <option value="other" ${debt.liability_type === 'other' ? 'selected' : ''}>Other</option>
                    </select>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Current Balance *</label>
                        <input type="number" name="current_balance" step="0.01" value="${debt.current_balance}" required>
                    </div>
                    
                    <div class="form-group">
                        <label>Interest Rate (%) *</label>
                        <input type="number" id="edit_interest_rate" name="interest_rate" step="0.01" value="${debt.interest_rate}" required onchange="calculateEditLoanPayment()">
                    </div>
                </div>
                
                <div class="form-group">
                    <label>Original Loan Amount</label>
                    <input type="number" id="edit_principal_amount" name="principal_amount" step="0.01" value="${debt.principal_amount || ''}" onchange="calculateEditLoanPayment()">
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Term (months)</label>
                        <input type="number" id="edit_term_months" name="term_months" value="${debt.term_months || ''}" onchange="calculateEditLoanPayment()">
                        <small>Loan term length</small>
                    </div>
                    
                    <div class="form-group">
                        <label>Start Date</label>
                        <input type="date" name="start_date" value="${debt.start_date ? debt.start_date.split('T')[0] : ''}">
                    </div>
                </div>
                
                <div class="form-group">
                    <label>Monthly Payment (P+I only)</label>
                    <input type="number" id="edit_monthly_payment" name="monthly_payment" step="0.01" value="${debt.monthly_payment || 0}">
                    <small id="edit-payment-help">Excludes escrow/PMI</small>
                </div>
                
                <div class="form-actions">
                    <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                    <button type="submit" class="btn-primary">Save Changes</button>
                </div>
            </form>
        `);
        
        document.body.appendChild(modal);
        modal.classList.add('active');
    } catch (error) {
        console.error('Error loading debt for edit:', error);
        alert('Error loading debt data');
    }
}

async function submitEditDebt(event, id) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const data = {
        name: formData.get('name'),
        liability_type: formData.get('liability_type'),
        current_balance: parseFloat(formData.get('current_balance')),
        interest_rate: parseFloat(formData.get('interest_rate'))
    };
    
    // Optional fields
    if (formData.get('principal_amount')) {
        data.principal_amount = parseFloat(formData.get('principal_amount'));
    }
    if (formData.get('monthly_payment')) {
        data.monthly_payment = parseFloat(formData.get('monthly_payment'));
    }
    if (formData.get('start_date')) {
        data.start_date = new Date(formData.get('start_date')).toISOString();
    }
    if (formData.get('term_months')) {
        data.term_months = parseInt(formData.get('term_months'));
    }
    
    try {
        const response = await authFetch(`${API_BASE}/liabilities/${id}`, {
            method: 'PUT',
            body: data
        });
        
        if (response.ok) {
            showNotification('Debt updated successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Could not update debt'));
        }
    } catch (error) {
        console.error('Error updating debt:', error);
        alert('Error updating debt: ' + error.message);
    }
}

async function deleteDebt(id) {
    if (!confirm('Are you sure you want to delete this debt?')) return;
    
    try {
        await authFetch(`${API_BASE}/liabilities/${id}`, { method: 'DELETE' });
        loadDashboard();
    } catch (error) {
        console.error('Error deleting debt:', error);
    }
}

async function deleteExpense(id) {
    if (!confirm('Are you sure you want to delete this expense?')) return;
    
    try {
        await authFetch(`${API_BASE}/expenses/${id}`, { method: 'DELETE' });
        loadDashboard();
    } catch (error) {
        console.error('Error deleting expense:', error);
    }
}

async function refreshInvestment(id) {
    try {
        const response = await authFetch(`${API_BASE}/investments/${id}/refresh`, { method: 'POST' });
        if (response.ok) {
            alert('Investment value refreshed!');
            loadDashboard();
        }
    } catch (error) {
        console.error('Error refreshing investment:', error);
        alert('Error refreshing investment value');
    }
}

async function deleteInvestment(id) {
    if (!confirm('Are you sure you want to delete this investment?')) return;
    
    try {
        await authFetch(`${API_BASE}/investments/${id}`, { method: 'DELETE' });
        loadDashboard();
    } catch (error) {
        console.error('Error deleting investment:', error);
    }
}

async function deleteIncome(id) {
    if (!confirm('Are you sure you want to delete this income source?')) return;
    
    try {
        await authFetch(`${API_BASE}/income/${id}`, { method: 'DELETE' });
        loadDashboard();
    } catch (error) {
        console.error('Error deleting income:', error);
    }
}

// Modal Functions
function showAddAssetModal() {
    const modal = createModal('Add Asset', `
        <form id="assetForm" onsubmit="submitAsset(event)">
            <div class="form-group">
                <label>Asset Name *</label>
                <input type="text" name="name" required placeholder="e.g., My House, 2021 Toyota Camry">
            </div>
            
            <div class="form-group">
                <label>Asset Type *</label>
                <select name="asset_type" required onchange="toggleAssetFields(this.value)">
                    <option value="">Select type...</option>
                    <option value="house">House/Real Estate</option>
                    <option value="car">Car/Vehicle</option>
                    <option value="other">Other (Collectibles, Instruments, etc.)</option>
                </select>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Purchase Price *</label>
                    <input type="number" name="purchase_price" required step="0.01" placeholder="0.00">
                </div>
                
                <div class="form-group">
                    <label>Purchase Date *</label>
                    <input type="date" name="purchase_date" required>
                </div>
            </div>
            
            <div class="form-group">
                <label>Current Value *</label>
                <input type="number" name="current_value" required step="0.01" placeholder="0.00">
            </div>
            
            <!-- House specific fields -->
            <div id="houseFields" style="display: none;">
                <div class="form-group">
                    <label>Address</label>
                    <input type="text" name="address" placeholder="123 Main St, City, State ZIP">
                    <small>Required for HomeHarvest live data</small>
                </div>
            </div>
            
            <!-- Car specific fields -->
            <div id="carFields" style="display: none;">
                <div class="form-row">
                    <div class="form-group">
                        <label>Year</label>
                        <input type="number" name="year" placeholder="2021">
                    </div>
                    <div class="form-group">
                        <label>Make</label>
                        <input type="text" name="make" placeholder="Toyota">
                    </div>
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label>Model</label>
                        <input type="text" name="model" placeholder="Camry">
                    </div>
                    <div class="form-group">
                        <label>Mileage</label>
                        <input type="number" name="mileage" placeholder="25000">
                    </div>
                </div>
                <small>Year, Make, Model required for KBB live data</small>
            </div>
            
            <!-- Other items fields -->
            <div id="otherFields" style="display: none;">
                <div class="form-group">
                    <label>Description</label>
                    <textarea name="item_description" rows="2" placeholder="Describe the item..."></textarea>
                </div>
                <div class="form-group">
                    <label>eBay Search Term</label>
                    <input type="text" name="ebay_search_term" placeholder="Yamaha C3 Grand Piano">
                    <small>Used for eBay market data lookups</small>
                </div>
            </div>
            
            <div class="form-group">
                <label>Annual Depreciation Rate (%)</label>
                <input type="number" name="annual_depreciation_rate" step="0.1" value="0" placeholder="0.0">
                <small>Optional: Set expected annual depreciation percentage</small>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Add Asset</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
}

function toggleAssetFields(type) {
    document.getElementById('houseFields').style.display = type === 'house' ? 'block' : 'none';
    document.getElementById('carFields').style.display = type === 'car' ? 'block' : 'none';
    document.getElementById('otherFields').style.display = type === 'other' ? 'block' : 'none';
}

async function submitAsset(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const data = {
        name: formData.get('name'),
        asset_type: formData.get('asset_type'),
        purchase_price: parseFloat(formData.get('purchase_price')),
        purchase_date: new Date(formData.get('purchase_date')).toISOString(),
        current_value: parseFloat(formData.get('current_value')),
        annual_depreciation_rate: parseFloat(formData.get('annual_depreciation_rate')) || 0
    };
    
    // Add type-specific fields
    if (data.asset_type === 'house') {
        data.address = formData.get('address') || null;
    } else if (data.asset_type === 'car') {
        data.year = formData.get('year') ? parseInt(formData.get('year')) : null;
        data.make = formData.get('make') || null;
        data.model = formData.get('model') || null;
        data.mileage = formData.get('mileage') ? parseInt(formData.get('mileage')) : null;
    } else if (data.asset_type === 'other') {
        data.item_description = formData.get('item_description') || null;
        data.ebay_search_term = formData.get('ebay_search_term') || null;
    }
    
    try {
        const response = await authFetch(`${API_BASE}/assets/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Asset added successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to add asset'));
        }
    } catch (error) {
        console.error('Error adding asset:', error);
        alert('Error adding asset: ' + error.message);
    }
}

function showAddDebtModal() {
    const modal = createModal('Add Debt/Liability', `
        <form id="debtForm" onsubmit="submitDebt(event)">
            <div class="form-group">
                <label>Debt Name *</label>
                <input type="text" name="name" required placeholder="e.g., Home Mortgage, Car Loan, Credit Card">
            </div>
            
            <div class="form-group">
                <label>Debt Type *</label>
                <select name="liability_type" required onchange="toggleDebtFields(this.value)">
                    <option value="">Select type...</option>
                    <option value="mortgage">Mortgage</option>
                    <option value="auto_loan">Auto Loan</option>
                    <option value="personal_loan">Personal Loan</option>
                    <option value="credit_card">Credit Card</option>
                    <option value="other">Other</option>
                </select>
                <small>For credit cards, only balance and interest rate are required</small>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Current Balance *</label>
                    <input type="number" name="current_balance" required step="0.01" placeholder="0.00">
                </div>
                
                <div class="form-group">
                    <label>Interest Rate (%) *</label>
                    <input type="number" id="interest_rate" name="interest_rate" required step="0.01" placeholder="6.99" onchange="calculateLoanPayment()">
                </div>
            </div>
            
            <div id="loanFields">
                <div class="form-group">
                    <label>Original Loan Amount</label>
                    <input type="number" id="principal_amount" name="principal_amount" step="0.01" placeholder="0.00" onchange="calculateLoanPayment()">
                    <small>Optional for credit cards</small>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Term (months)</label>
                        <input type="number" id="term_months" name="term_months" placeholder="360" onchange="calculateLoanPayment()">
                        <small>Loan term length (e.g., 360 for 30 years)</small>
                    </div>
                    
                    <div class="form-group">
                        <label>Start Date</label>
                        <input type="date" name="start_date">
                        <small>When the loan started</small>
                    </div>
                </div>
                
                <div class="form-group">
                    <label>Monthly Payment (Principal + Interest only)</label>
                    <input type="number" id="monthly_payment" name="monthly_payment" step="0.01" placeholder="0.00" value="0">
                    <small id="payment-help">Will auto-calculate when you enter loan amount, rate, and term</small>
                </div>
            </div>
            
            <div class="form-group">
                <label>Link to Asset (Optional)</label>
                <select name="asset_id" id="assetSelect">
                    <option value="">None</option>
                </select>
                <small>Link this debt to an asset to track equity</small>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Add Debt</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
    
    // Load assets for linking
    loadAssetsForSelect();
}

function toggleDebtFields(debtType) {
    const loanFields = document.getElementById('loanFields');
    if (debtType === 'credit_card') {
        loanFields.style.display = 'none';
    } else {
        loanFields.style.display = 'block';
    }
}

function calculateLoanPayment() {
    const principalInput = document.getElementById('principal_amount');
    const rateInput = document.getElementById('interest_rate');
    const termInput = document.getElementById('term_months');
    const paymentInput = document.getElementById('monthly_payment');
    const helpText = document.getElementById('payment-help');
    
    if (!principalInput || !rateInput || !termInput || !paymentInput) return;
    
    const principal = parseFloat(principalInput.value) || 0;
    const annualRate = parseFloat(rateInput.value) || 0;
    const months = parseInt(termInput.value) || 0;
    
    if (principal > 0 && annualRate > 0 && months > 0) {
        // Calculate monthly payment using amortization formula
        // M = P * [r(1+r)^n] / [(1+r)^n - 1]
        const monthlyRate = annualRate / 12 / 100;
        const payment = principal * (monthlyRate * Math.pow(1 + monthlyRate, months)) / (Math.pow(1 + monthlyRate, months) - 1);
        
        paymentInput.value = payment.toFixed(2);
        helpText.textContent = `Calculated: $${payment.toFixed(2)}/month (Principal + Interest only, excludes escrow/PMI)`;
        helpText.style.color = 'var(--success-color)';
    } else {
        helpText.textContent = 'Will auto-calculate when you enter loan amount, rate, and term';
        helpText.style.color = 'var(--text-secondary)';
    }
}

function calculateEditLoanPayment() {
    const principalInput = document.getElementById('edit_principal_amount');
    const rateInput = document.getElementById('edit_interest_rate');
    const termInput = document.getElementById('edit_term_months');
    const paymentInput = document.getElementById('edit_monthly_payment');
    const helpText = document.getElementById('edit-payment-help');
    
    if (!principalInput || !rateInput || !termInput || !paymentInput) return;
    
    const principal = parseFloat(principalInput.value) || 0;
    const annualRate = parseFloat(rateInput.value) || 0;
    const months = parseInt(termInput.value) || 0;
    
    if (principal > 0 && annualRate > 0 && months > 0) {
        // Calculate monthly payment using amortization formula
        const monthlyRate = annualRate / 12 / 100;
        const payment = principal * (monthlyRate * Math.pow(1 + monthlyRate, months)) / (Math.pow(1 + monthlyRate, months) - 1);
        
        paymentInput.value = payment.toFixed(2);
        helpText.textContent = `Calculated: $${payment.toFixed(2)}/month (P+I only, excludes escrow/PMI)`;
        helpText.style.color = 'var(--success-color)';
    } else {
        helpText.textContent = 'Excludes escrow/PMI';
        helpText.style.color = 'var(--text-secondary)';
    }
}

async function loadAssetsForSelect() {
    try {
        const response = await authFetch(`${API_BASE}/assets/`);
        const assets = await response.json();
        
        const select = document.getElementById('assetSelect');
        assets.forEach(asset => {
            const option = document.createElement('option');
            option.value = asset.id;
            option.textContent = asset.name;
            select.appendChild(option);
        });
    } catch (error) {
        console.error('Error loading assets:', error);
    }
}

async function submitDebt(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const data = {
        name: formData.get('name'),
        liability_type: formData.get('liability_type'),
        current_balance: parseFloat(formData.get('current_balance')),
        interest_rate: parseFloat(formData.get('interest_rate')),
        is_active: true
    };
    
    // Optional fields
    if (formData.get('principal_amount')) {
        data.principal_amount = parseFloat(formData.get('principal_amount'));
    }
    if (formData.get('monthly_payment')) {
        data.monthly_payment = parseFloat(formData.get('monthly_payment'));
    } else {
        data.monthly_payment = 0;
    }
    if (formData.get('start_date')) {
        data.start_date = new Date(formData.get('start_date')).toISOString();
    }
    if (formData.get('term_months')) {
        data.term_months = parseInt(formData.get('term_months'));
    }
    if (formData.get('asset_id')) {
        data.asset_id = parseInt(formData.get('asset_id'));
    }
    
    try {
        const response = await authFetch(`${API_BASE}/liabilities/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Debt added successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to add debt'));
        }
    } catch (error) {
        console.error('Error adding debt:', error);
        alert('Error adding debt: ' + error.message);
    }
}

function showAddExpenseModal() {
    const modal = createModal('Add Expense', `
        <form id="expenseForm" onsubmit="submitExpense(event)">
            <div class="form-group">
                <label>Expense Name *</label>
                <input type="text" name="name" required placeholder="e.g., Groceries, Gas, Insurance">
            </div>
            
            <div class="form-group">
                <label>Category</label>
                <input type="text" name="category" placeholder="e.g., food, utilities, insurance">
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Amount *</label>
                    <input type="number" name="amount" required step="0.01" placeholder="0.00">
                </div>
                
                <div class="form-group">
                    <label>Frequency *</label>
                    <select name="frequency" required>
                        <option value="monthly">Monthly</option>
                        <option value="weekly">Weekly</option>
                        <option value="daily">Daily</option>
                        <option value="yearly">Yearly</option>
                    </select>
                </div>
            </div>
            
            <div class="form-group">
                <label>Due Date (day of month)</label>
                <input type="number" name="due_date" min="1" max="31" placeholder="15">
                <small>For monthly expenses</small>
            </div>
            
            <div class="form-group">
                <label>Notes</label>
                <textarea name="notes" rows="2" placeholder="Additional details..."></textarea>
            </div>
            
            <div class="form-group">
                <label class="auto-update-label">
                    <input type="checkbox" name="is_recurring" checked>
                    <span>Recurring Expense</span>
                </label>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Add Expense</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
}

async function submitExpense(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const data = {
        name: formData.get('name'),
        category: formData.get('category') || null,
        amount: parseFloat(formData.get('amount')),
        frequency: formData.get('frequency'),
        due_date: formData.get('due_date') ? parseInt(formData.get('due_date')) : null,
        notes: formData.get('notes') || null,
        is_recurring: formData.get('is_recurring') === 'on',
        is_active: true
    };
    
    try {
        const response = await authFetch(`${API_BASE}/expenses/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Expense added successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to add expense'));
        }
    } catch (error) {
        console.error('Error adding expense:', error);
        alert('Error adding expense: ' + error.message);
    }
}

function showAddInvestmentModal() {
    const modal = createModal('Add Investment', `
        <form id="investmentForm" onsubmit="submitInvestment(event)">
            <div class="form-group">
                <label>Investment Name *</label>
                <input type="text" name="name" required placeholder="e.g., Apple Stock, S&P 500 Fund">
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Type *</label>
                    <select name="investment_type" required>
                        <option value="stock">Stock</option>
                        <option value="etf">ETF</option>
                        <option value="mutual_fund">Mutual Fund</option>
                        <option value="bond">Bond</option>
                        <option value="crypto">Cryptocurrency</option>
                        <option value="other">Other</option>
                    </select>
                </div>
                
                <div class="form-group">
                    <label>Ticker Symbol</label>
                    <input type="text" name="ticker_symbol" placeholder="AAPL, SPY, etc.">
                </div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Quantity *</label>
                    <input type="number" name="quantity" required step="0.0001" placeholder="10">
                </div>
                
                <div class="form-group">
                    <label>Purchase Price *</label>
                    <input type="number" name="purchase_price" required step="0.01" placeholder="150.00">
                </div>
            </div>
            
            <div class="form-group">
                <label>Purchase Date *</label>
                <input type="date" name="purchase_date" required>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Current Price *</label>
                    <input type="number" name="current_price" required step="0.01" placeholder="180.00">
                </div>
                
                <div class="form-group">
                    <label>Current Value</label>
                    <input type="number" name="current_value" step="0.01" placeholder="Auto-calculated" readonly style="background: #0f172a;">
                </div>
            </div>
            
            <div class="form-group">
                <label class="auto-update-label">
                    <input type="checkbox" name="use_sp500_estimate">
                    <span>Use S&P 500 Returns for Estimates</span>
                </label>
                <small>If enabled, applies S&P 500 daily returns to this investment</small>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Add Investment</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
    
    // Auto-calculate current value
    const form = modal.querySelector('form');
    const quantity = form.querySelector('[name="quantity"]');
    const currentPrice = form.querySelector('[name="current_price"]');
    const currentValue = form.querySelector('[name="current_value"]');
    
    [quantity, currentPrice].forEach(input => {
        input.addEventListener('input', () => {
            const q = parseFloat(quantity.value) || 0;
            const p = parseFloat(currentPrice.value) || 0;
            currentValue.value = (q * p).toFixed(2);
        });
    });
}

async function submitInvestment(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const quantity = parseFloat(formData.get('quantity'));
    const currentPrice = parseFloat(formData.get('current_price'));
    
    const data = {
        name: formData.get('name'),
        investment_type: formData.get('investment_type'),
        ticker_symbol: formData.get('ticker_symbol') || null,
        quantity: quantity,
        purchase_price: parseFloat(formData.get('purchase_price')),
        purchase_date: new Date(formData.get('purchase_date')).toISOString(),
        current_price: currentPrice,
        current_value: quantity * currentPrice,
        use_sp500_estimate: formData.get('use_sp500_estimate') === 'on'
    };
    
    try {
        const response = await authFetch(`${API_BASE}/investments/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Investment added successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to add investment'));
        }
    } catch (error) {
        console.error('Error adding investment:', error);
        alert('Error adding investment: ' + error.message);
    }
}

function showAddIncomeModal() {
    const modal = createModal('Add Income Source', `
        <form id="incomeForm" onsubmit="submitIncome(event)">
            <div class="form-group">
                <label>Income Source Name *</label>
                <input type="text" name="name" required placeholder="e.g., Salary, Freelance, Rental Income">
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Amount *</label>
                    <input type="number" name="amount" required step="0.01" placeholder="0.00">
                </div>
                
                <div class="form-group">
                    <label>Frequency *</label>
                    <select name="frequency" required>
                        <option value="monthly">Monthly</option>
                        <option value="bi-weekly">Bi-Weekly</option>
                        <option value="weekly">Weekly</option>
                        <option value="yearly">Yearly</option>
                    </select>
                </div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Growth Type</label>
                    <select name="growth_type">
                        <option value="fixed">Fixed (no growth)</option>
                        <option value="linear">Linear (same raise each year)</option>
                        <option value="compound">Compound (raises compound)</option>
                    </select>
                    <small>How income grows over time</small>
                </div>
                
                <div class="form-group">
                    <label>Annual Raise %</label>
                    <input type="number" name="annual_raise_percentage" step="0.1" value="3.0" placeholder="3.0">
                    <small>Expected annual raise percentage</small>
                </div>
            </div>
            
            <div class="form-group">
                <label>Expected End Date</label>
                <input type="date" name="expected_end_date">
                <small>For temporary income sources (leave blank for permanent)</small>
            </div>
            
            <div class="form-group">
                <label>Notes</label>
                <textarea name="notes" rows="2" placeholder="Additional details..."></textarea>
            </div>
            
            <div class="form-group">
                <label class="auto-update-label">
                    <input type="checkbox" name="is_recurring" checked>
                    <span>Recurring Income</span>
                </label>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Add Income</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
}

async function submitIncome(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const data = {
        name: formData.get('name'),
        amount: parseFloat(formData.get('amount')),
        frequency: formData.get('frequency'),
        notes: formData.get('notes') || null,
        is_recurring: formData.get('is_recurring') === 'on',
        is_active: true,
        growth_type: formData.get('growth_type'),
        annual_raise_percentage: parseFloat(formData.get('annual_raise_percentage')) || 3.0
    };
    
    if (formData.get('expected_end_date')) {
        data.expected_end_date = formData.get('expected_end_date');
    }
    
    try {
        const response = await authFetch(`${API_BASE}/income/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Income source added successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to add income'));
        }
    } catch (error) {
        console.error('Error adding income:', error);
        alert('Error adding income: ' + error.message);
    }
}

function recordPayment(id) {
    const modal = createModal('Record Payment', `
        <form id="paymentForm" onsubmit="submitPayment(event, ${id})">
            <div class="form-group">
                <label>Payment Amount *</label>
                <input type="number" name="payment_amount" required step="0.01" placeholder="0.00">
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>Principal Paid *</label>
                    <input type="number" name="principal_paid" required step="0.01" placeholder="0.00">
                </div>
                
                <div class="form-group">
                    <label>Interest Paid *</label>
                    <input type="number" name="interest_paid" required step="0.01" placeholder="0.00">
                </div>
            </div>
            
            <small>Principal + Interest should equal Payment Amount</small>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-primary">Record Payment</button>
            </div>
        </form>
    `);
    
    document.body.appendChild(modal);
    modal.classList.add('active');
}

async function submitPayment(event, liabilityId) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    
    const data = {
        payment_amount: parseFloat(formData.get('payment_amount')),
        principal_paid: parseFloat(formData.get('principal_paid')),
        interest_paid: parseFloat(formData.get('interest_paid'))
    };
    
    try {
        const response = await authFetch(`${API_BASE}/liabilities/${liabilityId}/payments`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            showNotification('Payment recorded successfully!', 'success');
            closeModal();
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to record payment'));
        }
    } catch (error) {
        console.error('Error recording payment:', error);
        alert('Error recording payment: ' + error.message);
    }
}

// Modal Helper Functions
function createModal(title, content) {
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h2>${title}</h2>
                <button class="close-modal" onclick="closeModal()">×</button>
            </div>
            ${content}
        </div>
    `;
    return modal;
}

function closeModal() {
    const modal = document.querySelector('.modal.active');
    if (modal) {
        modal.classList.remove('active');
        setTimeout(() => modal.remove(), 300);
    }
}

// Utility Functions
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2
    }).format(amount);
}

// ==================== STATEMENTS ====================

let currentStatementId = null;
let incomeProjectionChart = null;
let payoffScenarioChart = null;

async function uploadStatement(event) {
    const file = event.target.files[0];
    if (!file) return;
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        showNotification('Uploading and parsing statement...', 'info');
        const token = localStorage.getItem('auth_token');
        const response = await fetch(`${API_BASE}/statements/upload`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`
            },
            body: formData
        });
        
        if (response.ok) {
            const result = await response.json();
            showNotification(`Statement uploaded! ${result.transaction_count} transactions parsed.`, 'success');
            loadStatements();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to upload statement'));
        }
        
        // Reset file input
        event.target.value = '';
    } catch (error) {
        console.error('Error uploading statement:', error);
        alert('Error uploading statement: ' + error.message);
        event.target.value = '';
    }
}

async function loadStatements() {
    try {
        const response = await authFetch(`${API_BASE}/statements/`);
        const statements = await response.json();
        
        const container = document.getElementById('statementsList');
        container.innerHTML = '';
        
        if (statements.length === 0) {
            container.innerHTML = '<p style="color: var(--text-secondary); text-align: center; padding: 2rem;">No statements uploaded yet. Click "Upload Statement" to get started.</p>';
            return;
        }
        
        statements.forEach(stmt => {
            const card = document.createElement('div');
            card.className = 'item-card';
            const statusColor = stmt.status === 'error' ? 'negative' : stmt.status === 'categorized' ? 'positive' : '';
            card.innerHTML = `
                <div class="item-info">
                    <h3>📄 ${stmt.filename}</h3>
                    <div class="item-details">
                        <div class="item-detail">
                            <span class="label">Upload Date</span>
                            <span class="value">${new Date(stmt.upload_date).toLocaleDateString()}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Transactions</span>
                            <span class="value">${stmt.transaction_count}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Status</span>
                            <span class="value ${statusColor}">${stmt.status}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">File Type</span>
                            <span class="value">${stmt.file_type || 'N/A'}</span>
                        </div>
                    </div>
                </div>
                <div class="item-actions">
                    <button class="btn-secondary" onclick="viewTransactions(${stmt.id})">View Transactions</button>
                    <button class="btn-secondary" onclick="categorizeStatement(${stmt.id}, false)">Auto-Categorize</button>
                    <button class="btn-danger" onclick="deleteStatement(${stmt.id})">Delete</button>
                </div>
            `;
            container.appendChild(card);
        });
    } catch (error) {
        console.error('Error loading statements:', error);
    }
}

async function viewTransactions(statementId) {
    currentStatementId = statementId;
    
    try {
        const response = await authFetch(`${API_BASE}/statements/${statementId}/transactions`);
        const transactions = await response.json();
        
        const view = document.getElementById('transactionsView');
        const list = document.getElementById('transactionsList');
        
        view.style.display = 'block';
        list.innerHTML = '';
        
        if (transactions.length === 0) {
            list.innerHTML = '<p style="color: var(--text-secondary); text-align: center; padding: 1rem;">No transactions found.</p>';
            return;
        }
        
        transactions.forEach(tx => {
            const card = document.createElement('div');
            card.className = 'item-card';
            const amountClass = tx.amount > 0 ? 'positive' : 'negative';
            const amountSign = tx.amount > 0 ? '+' : '';
            const categoryColor = tx.is_categorized ? (tx.transaction_type === 'income' ? 'positive' : 'negative') : '';
            
            card.innerHTML = `
                <div class="item-info">
                    <h3>${tx.description}</h3>
                    <div class="item-details">
                        <div class="item-detail">
                            <span class="label">Date</span>
                            <span class="value">${new Date(tx.date).toLocaleDateString()}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Amount</span>
                            <span class="value ${amountClass}">${amountSign}${formatCurrency(Math.abs(tx.amount))}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Type</span>
                            <span class="value ${categoryColor}">${tx.transaction_type || 'Uncategorized'}</span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Category</span>
                            <span class="value">
                                <select onchange="updateTransactionCategory(${tx.id}, this.value, 'category')" style="background: var(--bg-color); border: 1px solid var(--border-color); color: var(--text-primary); padding: 0.25rem; border-radius: 4px;">
                                    <option value="">${tx.category || 'Select...'}</option>
                                    <option value="income">Income</option>
                                    <option value="shopping">Shopping</option>
                                    <option value="gas">Gas</option>
                                    <option value="groceries">Groceries</option>
                                    <option value="dining">Dining</option>
                                    <option value="utilities">Utilities</option>
                                    <option value="transportation">Transportation</option>
                                    <option value="entertainment">Entertainment</option>
                                    <option value="healthcare">Healthcare</option>
                                    <option value="insurance">Insurance</option>
                                    <option value="fitness">Fitness</option>
                                    <option value="other">Other</option>
                                </select>
                            </span>
                        </div>
                        <div class="item-detail">
                            <span class="label">Recurring</span>
                            <span class="value">${tx.is_recurring ? 'Yes' : 'No'}</span>
                        </div>
                    </div>
                </div>
            `;
            list.appendChild(card);
        });
        
        // Scroll to transactions view
        view.scrollIntoView({ behavior: 'smooth' });
    } catch (error) {
        console.error('Error loading transactions:', error);
    }
}

async function categorizeStatement(statementId, createRecords) {
    try {
        showNotification('Categorizing transactions...', 'info');
        const response = await authFetch(`${API_BASE}/statements/${statementId}/categorize`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ create_income_expenses: createRecords })
        });
        
        if (response.ok) {
            const result = await response.json();
            let msg = `Categorized ${result.categorized} transactions!`;
            if (createRecords && result.income_created > 0) {
                msg += ` Created ${result.income_created} income records.`;
            }
            if (createRecords && result.expenses_created > 0) {
                msg += ` Created ${result.expenses_created} expense records.`;
            }
            showNotification(msg, 'success');
            loadStatements();
            if (currentStatementId === statementId) {
                viewTransactions(statementId);
            }
            // Reload dashboard to show new income/expense records
            loadDashboard();
        } else {
            const error = await response.json();
            alert('Error: ' + (error.detail || 'Failed to categorize'));
        }
    } catch (error) {
        console.error('Error categorizing:', error);
        alert('Error categorizing transactions: ' + error.message);
    }
}

async function updateTransactionCategory(transactionId, value, field) {
    // Find the statement ID from current view
    if (!currentStatementId) return;
    
    try {
        const update = {};
        update[field] = value;
        
        const response = await authFetch(`${API_BASE}/statements/${currentStatementId}/transactions/${transactionId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(update)
        });
        
        if (response.ok) {
            showNotification('Transaction updated!', 'success');
        }
    } catch (error) {
        console.error('Error updating transaction:', error);
    }
}

async function deleteStatement(statementId) {
    if (!confirm('Are you sure you want to delete this statement and all its transactions?')) return;
    
    try {
        await authFetch(`${API_BASE}/statements/${statementId}`, { method: 'DELETE' });
        showNotification('Statement deleted.', 'success');
        loadStatements();
        document.getElementById('transactionsView').style.display = 'none';
    } catch (error) {
        console.error('Error deleting statement:', error);
    }
}

// ==================== INCOME PROJECTION ====================

async function loadIncomeProjection() {
    const monthsSelect = document.getElementById('projectionMonths');
    const months = monthsSelect ? parseInt(monthsSelect.value) : 60;
    
    try {
        const response = await authFetch(`${API_BASE}/dashboard/income-projection?months=${months}`);
        const data = await response.json();
        
        if (data.projection && data.projection.length > 0) {
            renderIncomeProjectionChart(data.projection);
        }
    } catch (error) {
        console.error('Error loading income projection:', error);
    }
}

function renderIncomeProjectionChart(projection) {
    const canvas = document.getElementById('incomeProjectionChart');
    if (!canvas) return;
    
    if (incomeProjectionChart) {
        incomeProjectionChart.destroy();
    }
    
    const labels = projection.map(p => {
        const d = new Date(p.date);
        return d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' });
    });
    
    const incomeData = projection.map(p => p.total_income);
    
    const ctx = canvas.getContext('2d');
    
    incomeProjectionChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Projected Monthly Income',
                data: incomeData,
                borderColor: 'rgb(34, 197, 94)',
                backgroundColor: 'rgba(34, 197, 94, 0.15)',
                borderWidth: 2,
                fill: true,
                tension: 0.3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Projected Income Over Time',
                    color: '#f1f5f9',
                    font: { size: 14, weight: 'bold' }
                },
                legend: {
                    labels: { color: '#f1f5f9' }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return 'Income: ' + formatCurrency(context.parsed.y);
                        }
                    }
                }
            },
            scales: {
                x: {
                    ticks: { color: '#94a3b8' },
                    grid: { color: '#334155' }
                },
                y: {
                    ticks: {
                        color: '#94a3b8',
                        callback: function(value) { return '$' + (value / 1000).toFixed(0) + 'k'; }
                    },
                    grid: { color: '#334155' },
                    title: { display: true, text: 'Monthly Income ($)', color: '#f1f5f9' }
                }
            }
        }
    });
}

// ==================== PAYOFF SCENARIO ====================

async function loadPayoffScenario() {
    try {
        const response = await authFetch(`${API_BASE}/dashboard/payoff-scenario`);
        const data = await response.json();
        
        // Update summary
        document.getElementById('avalancheInterest').textContent = formatCurrency(data.total_interest_avalanche || 0);
        document.getElementById('snowballInterest').textContent = formatCurrency(data.total_interest_snowball || 0);
        
        if (data.debt_free_date) {
            const dt = new Date(data.debt_free_date);
            document.getElementById('scenarioDebtFreeDate').textContent = 
                dt.toLocaleDateString() + ` (${data.months_to_debt_free} months)`;
        } else {
            document.getElementById('scenarioDebtFreeDate').textContent = 'Unable to calculate';
        }
        
        if (data.debt_free_with_extra && data.debt_free_with_extra.debt_free_date) {
            const dt = new Date(data.debt_free_with_extra.debt_free_date);
            document.getElementById('scenarioWithExtra').textContent = 
                dt.toLocaleDateString() + ` (${data.debt_free_with_extra.months_to_debt_free} months)`;
        } else {
            document.getElementById('scenarioWithExtra').textContent = 'N/A';
        }
        
        // Render chart
        renderPayoffScenarioChart(data.monthly_schedule || []);
    } catch (error) {
        console.error('Error loading payoff scenario:', error);
    }
}

function renderPayoffScenarioChart(schedule) {
    const canvas = document.getElementById('payoffScenarioChart');
    if (!canvas) return;
    
    if (payoffScenarioChart) {
        payoffScenarioChart.destroy();
    }
    
    if (schedule.length === 0) {
        return;
    }
    
    // Collect all debt names
    const debtNames = new Set();
    schedule.forEach(s => {
        s.debts.forEach(d => debtNames.add(d.name));
    });
    
    const colorPalette = [
        'rgb(239, 68, 68)', 'rgb(245, 158, 11)', 'rgb(234, 179, 8)',
        'rgb(34, 197, 94)', 'rgb(59, 130, 246)', 'rgb(168, 85, 247)',
        'rgb(236, 72, 153)'
    ];
    
    const colors = {};
    Array.from(debtNames).forEach((name, i) => {
        colors[name] = colorPalette[i % colorPalette.length];
    });
    
    const labels = schedule.map(s => `Month ${s.month}`);
    const datasets = Array.from(debtNames).map(name => {
        return {
            label: name,
            data: schedule.map(s => {
                const debt = s.debts.find(d => d.name === name);
                return debt ? debt.balance : 0;
            }),
            borderColor: colors[name],
            backgroundColor: colors[name].replace('rgb', 'rgba').replace(')', ', 0.3)'),
            borderWidth: 2,
            fill: true,
            tension: 0.3
        };
    });
    
    // Add total
    datasets.push({
        label: 'Total Debt',
        data: schedule.map(s => s.debts.reduce((sum, d) => sum + d.balance, 0)),
        borderColor: '#000000',
        backgroundColor: 'rgba(0, 0, 0, 0.5)',
        borderWidth: 3,
        fill: true,
        tension: 0.3
    });
    
    const ctx = canvas.getContext('2d');
    
    payoffScenarioChart = new Chart(ctx, {
        type: 'line',
        data: { labels: labels, datasets: datasets },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                title: {
                    display: true,
                    text: 'Debt Payoff Timeline (Avalanche Method)',
                    color: '#f1f5f9',
                    font: { size: 14, weight: 'bold' }
                },
                legend: {
                    labels: { color: '#f1f5f9', padding: 10 }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return context.dataset.label + ': ' + formatCurrency(context.parsed.y);
                        }
                    }
                }
            },
            scales: {
                x: {
                    ticks: { color: '#94a3b8' },
                    grid: { color: '#334155' }
                },
                y: {
                    stacked: false,
                    ticks: {
                        color: '#94a3b8',
                        callback: function(value) { return '$' + (value / 1000).toFixed(0) + 'k'; }
                    },
                    grid: { color: '#334155' },
                    title: { display: true, text: 'Balance ($)', color: '#f1f5f9' }
                }
            }
        }
    });
}

