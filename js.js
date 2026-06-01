/* ===== SMART FINANCE MANAGER PRO - COMPLETE JS FRAMEWORK ===== */
/* ===== Version 2.0 - Professional Interactive System ===== */

/* ===== 1. GLOBAL CONFIGURATION ===== */
const SFM_CONFIG = {
    THEME_KEY: 'sfm-theme',
    USER_PREFERENCES: 'sfm-preferences',
    ANIMATION_DURATION: 300,
    CONFIRM_DELETE: true,
    AUTO_SAVE: true
};

/* ===== 2. THEME MANAGEMENT ===== */
class ThemeManager {
    static init() {
        this.loadTheme();
        this.bindThemeToggle();
    }

    static loadTheme() {
        const savedTheme = localStorage.getItem(SFM_CONFIG.THEME_KEY);
        if (savedTheme === 'dark') {
            document.body.classList.add('dark-mode');
            this.setThemeToggleIcon('sun');
        } else {
            this.setThemeToggleIcon('moon');
        }
    }

    static toggleTheme() {
        document.body.classList.toggle('dark-mode');
        const isDark = document.body.classList.contains('dark-mode');
        
        localStorage.setItem(SFM_CONFIG.THEME_KEY, isDark ? 'dark' : 'light');
        this.setThemeToggleIcon(isDark ? 'sun' : 'moon');
        
        // Trigger custom event for theme change
        document.dispatchEvent(new CustomEvent('themeChanged', { 
            detail: { isDark } 
        }));
    }

    static setThemeToggleIcon(iconName) {
        const toggleBtn = document.querySelector('.theme-toggle i');
        if (toggleBtn) {
            toggleBtn.className = `fas fa-${iconName}`;
        }
    }

    static bindThemeToggle() {
        document.addEventListener('click', (e) => {
            if (e.target.closest('.theme-toggle')) {
                this.toggleTheme();
            }
        });
    }
}

/* ===== 3. FORM VALIDATION & HANDLING ===== */
class FormManager {
    static init() {
        this.bindFormValidation();
        this.bindFormSubmission();
        this.initPasswordStrength();
    }

    static bindFormValidation() {
        document.addEventListener('input', (e) => {
            if (e.target.matches('.form-input, .form-select')) {
                this.validateField(e.target);
            }
        });
    }

    static validateField(field) {
        const value = field.value.trim();
        const fieldName = field.name || field.dataset.label;
        let isValid = true;
        let errorMessage = '';

        // Required field
        if (field.hasAttribute('required') && !value) {
            isValid = false;
            errorMessage = `${fieldName} is required`;
        }
        
        // Email validation
        else if (field.type === 'email' && value && !this.isValidEmail(value)) {
            isValid = false;
            errorMessage = 'Please enter a valid email address';
        }
        
        // Number validation
        else if (field.type === 'number' && value) {
            const numValue = parseFloat(value);
            if (isNaN(numValue) || numValue < 0) {
                isValid = false;
                errorMessage = 'Please enter a valid positive number';
            }
        }
        
        // Min length
        else if (field.hasAttribute('minlength') && value.length < parseInt(field.minLength)) {
            isValid = false;
            errorMessage = `Minimum ${field.minLength} characters required`;
        }

        this.showFieldValidation(field, isValid, errorMessage);
        return isValid;
    }

    static isValidEmail(email) {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    }

    static showFieldValidation(field, isValid, message) {
        const wrapper = field.closest('.form-group');
        let feedback = wrapper.querySelector('.field-feedback');
        
        if (!feedback) {
            feedback = document.createElement('div');
            feedback.className = 'field-feedback';
            wrapper.appendChild(feedback);
        }

        feedback.textContent = message;
        feedback.className = `field-feedback ${isValid ? 'valid' : 'invalid'}`;
        
        field.classList.toggle('is-valid', isValid);
        field.classList.toggle('is-invalid', !isValid);
    }

    static bindFormSubmission() {
        document.addEventListener('submit', async (e) => {
            e.preventDefault();
            const form = e.target;
            
            if (await this.validateForm(form)) {
                this.submitForm(form);
            }
        });
    }

    static async validateForm(form) {
        const fields = form.querySelectorAll('.form-input[required], .form-select[required]');
        let isValid = true;

        fields.forEach(field => {
            if (!this.validateField(field)) {
                isValid = false;
            }
        });

        return isValid;
    }

    static async submitForm(form) {
        const submitBtn = form.querySelector('button[type="submit"]');
        const wasLoading = submitBtn.classList.contains('loading');
        
        if (!wasLoading) {
            this.setLoadingState(submitBtn, true);
            
            try {
                const formData = new FormData(form);
                const response = await fetch(form.action, {
                    method: 'POST',
                    body: formData
                });

                if (response.ok) {
                    this.showNotification('Success!', 'Action completed successfully', 'success');
                    if (SFM_CONFIG.AUTO_SAVE) {
                        setTimeout(() => location.reload(), 1000);
                    }
                } else {
                    throw new Error('Server error');
                }
            } catch (error) {
                this.showNotification('Error!', error.message || 'Something went wrong', 'error');
            } finally {
                this.setLoadingState(submitBtn, false);
            }
        }
    }

    static setLoadingState(button, loading) {
        if (loading) {
            button.classList.add('loading');
            button.disabled = true;
            const originalText = button.innerHTML;
            button.dataset.originalText = originalText;
            button.innerHTML = `
                <span class="spinner"></span>
                <span>${button.dataset.loadingText || 'Processing...'}</span>
            `;
        } else {
            button.classList.remove('loading');
            button.disabled = false;
            button.innerHTML = button.dataset.originalText;
        }
    }

    static initPasswordStrength() {
        const passwordFields = document.querySelectorAll('input[type="password"]');
        passwordFields.forEach(field => {
            field.addEventListener('input', (e) => {
                this.updatePasswordStrength(e.target);
            });
        });
    }

    static updatePasswordStrength(field) {
        const strength = this.calculatePasswordStrength(field.value);
        const strengthBar = field.parentElement.querySelector('.password-strength .strength-bar');
        const requirements = field.parentElement.querySelectorAll('.requirement');
        
        if (strengthBar) {
            strengthBar.className = `strength-bar strength-${strength}`;
        }

        requirements.forEach((req, index) => {
            req.classList.toggle('met', strength > index);
        });
    }

    static calculatePasswordStrength(password) {
        let score = 0;
        if (password.length >= 8) score++;
        if (/[a-z]/.test(password)) score++;
        if (/[A-Z]/.test(password)) score++;
        if (/[0-9]/.test(password)) score++;
        if (/[^A-Za-z0-9]/.test(password)) score++;
        return Math.min(score, 4);
    }
}

/* ===== 4. NOTIFICATION SYSTEM ===== */
class NotificationManager {
    static init() {
        this.createNotificationContainer();
    }

    static createNotificationContainer() {
        let container = document.querySelector('.sfm-notifications');
        if (!container) {
            container = document.createElement('div');
            container.className = 'sfm-notifications';
            document.body.appendChild(container);
        }
    }

    static showNotification(title, message, type = 'info', duration = 5000) {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.innerHTML = `
            <div class="notification-header">
                <i class="notification-icon fas fa-${this.getIcon(type)}"></i>
                <div>
                    <div class="notification-title">${title}</div>
                    <div class="notification-message">${message}</div>
                </div>
                <button class="notification-close" onclick="NotificationManager.removeNotification(this.parentElement)">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;

        const container = document.querySelector('.sfm-notifications');
        container.appendChild(notification);

        // Auto remove
        setTimeout(() => this.removeNotification(notification), duration);
    }

    static getIcon(type) {
        const icons = {
            success: 'check-circle',
            error: 'exclamation-circle',
            warning: 'exclamation-triangle',
            info: 'info-circle'
        };
        return icons[type] || 'info-circle';
    }

    static removeNotification(notification) {
        notification.style.opacity = '0';
        notification.style.transform = 'translateX(100%)';
        setTimeout(() => notification.remove(), 300);
    }
}

/* ===== 5. CONFIRMATION DIALOGS ===== */
class ConfirmationDialog {
    static init() {
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-confirm]')) {
                e.preventDefault();
                this.showConfirmation(e.target);
            }
        });
    }

    static showConfirmation(trigger) {
        const message = trigger.dataset.confirm || 'Are you sure?';
        const title = trigger.dataset.confirmTitle || 'Confirm Action';
        
        if (confirm(`${title}\n\n${message}`)) {
            const url = trigger.href || trigger.dataset.href;
            if (url) {
                window.location.href = url;
            } else {
                trigger.closest('form').submit();
            }
        }
    }
}

/* ===== 6. CHARTS & DATA VISUALIZATION ===== */
class ChartManager {
    static init() {
        this.initCharts();
        this.bindChartResize();
    }

    static initCharts() {
        const charts = document.querySelectorAll('[data-chart]');
        charts.forEach(chartEl => {
            this.createChart(chartEl);
        });
    }

    static createChart(chartEl) {
        const type = chartEl.dataset.chart;
        const ctx = chartEl.getContext('2d');
        
        new Chart(ctx, {
            type: type || 'doughnut',
            data: this.parseChartData(chartEl.dataset),
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        labels: {
                            color: document.body.classList.contains('dark-mode') ? 'white' : '#2c3e50'
                        }
                    }
                },
                animation: {
                    duration: 1500,
                    easing: 'easeOutQuart'
                }
            }
        });
    }

    static parseChartData(dataset) {
        // Parse data-chart attributes
        return {
            labels: JSON.parse(dataset.labels || '[]'),
            datasets: [{
                data: JSON.parse(dataset.data || '[0, 0]'),
                backgroundColor: JSON.parse(dataset.colors || '["#3498db", "#e74c3c", "#2ecc71"]')
            }]
        };
    }

    static bindChartResize() {
        window.addEventListener('resize', () => {
            // Trigger chart resize
        });
    }
}

/* ===== 7. SIDEBAR & MOBILE MENU ===== */
class SidebarManager {
    static init() {
        this.bindMobileToggle();
        this.bindScrollBehavior();
    }

    static bindMobileToggle() {
        const toggleBtn = document.querySelector('.mobile-menu-toggle');
        const sidebar = document.querySelector('.sidebar');
        
        if (toggleBtn && sidebar) {
            toggleBtn.addEventListener('click', () => {
                sidebar.classList.toggle('mobile-open');
            });
        }
    }

    static bindScrollBehavior() {
        window.addEventListener('scroll', () => {
            const scrolled = window.scrollY;
            const sidebar = document.querySelector('.sidebar');
            if (scrolled > 100) {
                sidebar?.classList.add('scrolled');
            } else {
                sidebar?.classList.remove('scrolled');
            }
        });
    }
}

/* ===== 8. UTILITY FUNCTIONS ===== */
const SFMUtils = {
    formatCurrency(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            minimumFractionDigits: 0
        }).format(amount);
    },

    formatDate(dateString) {
        return new Intl.DateTimeFormat('en-IN', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        }).format(new Date(dateString));
    },

    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },

    copyToClipboard(text) {
        navigator.clipboard.writeText(text).then(() => {
            NotificationManager.showNotification('Copied!', 'Text copied to clipboard', 'success');
        });
    }
};

/* ===== 9. FLASH MESSAGE HANDLER ===== */
function handleFlashMessages() {
    const flashes = document.querySelectorAll('.flash-message');
    flashes.forEach((flash, index) => {
        setTimeout(() => {
            flash.style.opacity = '0';
            flash.style.transform = 'translateY(-20px)';
            setTimeout(() => flash.remove(), 300);
        }, (index + 1) * 4000);
    });
}

/* ===== 10. AUTO-REFRESH DATA ===== */
class AutoRefresh {
    static init() {
        const dashboard = document.querySelector('.dashboard-container');
        if (dashboard) {
            setInterval(() => {
                this.refreshDashboardStats();
            }, 30000); // 30 seconds
        }
    }

    static async refreshDashboardStats() {
        try {
            const response = await fetch('/api/stats');
            const stats = await response.json();
            this.updateStatsDisplay(stats);
        } catch (error) {
            console.warn('Stats refresh failed:', error);
        }
    }
}

/* ===== 11. MAIN INITIALIZATION ===== */
document.addEventListener('DOMContentLoaded', () => {
    // Initialize all managers
    ThemeManager.init();
    FormManager.init();
    NotificationManager.init();
    ConfirmationDialog.init();
    SidebarManager.init();
    
    // Handle flash messages
    handleFlashMessages();
    
    // Utils ready
    window.SFMUtils = SFMUtils;
    
    // Custom events
    document.addEventListener('themeChanged', (e) => {
        document.documentElement.style.setProperty('--bg-color', 
            e.detail.isDark ? '#121212' : '#f8f9fa');
    });
    
    console.log('🚀 Smart Finance Manager Pro JS Framework Loaded');
});

/* ===== 12. LEGACY COMPATIBILITY ===== */
function formAlert(message) {
    NotificationManager.showNotification('Alert', message, 'warning');
}

window.addEventListener("load", () => {
    // Legacy theme load
    ThemeManager.loadTheme();
    
    // Initialize charts if Chart.js is loaded
    if (typeof Chart !== 'undefined') {
        ChartManager.init();
    }
});

/* ===== 13. MOBILE RESPONSIVENESS ===== */
window.addEventListener('resize', SFMUtils.debounce(() => {
    // Handle responsive layouts
    const sidebar = document.querySelector('.sidebar');
    if (window.innerWidth < 1024 && sidebar) {
        sidebar.classList.remove('mobile-open');
    }
}, 250));