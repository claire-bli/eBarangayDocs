// Toast Notification System
class ToastManager {
  constructor() {
    this.container = this.createContainer();
  }

  createContainer() {
    let container = document.getElementById('toastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toastContainer';
      document.body.appendChild(container);
    }
    return container;
  }

  show(message, type = 'info', duration = 3000) {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icons = {
      success: '✓',
      error: '✕',
      warning: '⚠',
      info: 'ℹ'
    };

    const titles = {
      success: 'Success',
      error: 'Error',
      warning: 'Warning',
      info: 'Info'
    };

    toast.innerHTML = `
      <div class="toast-icon">${icons[type]}</div>
      <div class="toast-content">
        <div class="toast-title">${titles[type]}</div>
        <div class="toast-message">${message}</div>
      </div>
      <button class="toast-close" onclick="this.parentElement.remove()">×</button>
    `;

    this.container.appendChild(toast);

    setTimeout(() => {
      toast.style.animation = 'slideInRight 0.3s ease-out reverse';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }
}

const toast = new ToastManager();

// Scroll to Top Button
function initScrollToTop() {
  const button = document.createElement('button');
  button.id = 'scrollToTop';
  button.innerHTML = '↑';
  button.setAttribute('aria-label', 'Scroll to top');
  document.body.appendChild(button);

  window.addEventListener('scroll', () => {
    if (window.pageYOffset > 300) {
      button.classList.add('show');
    } else {
      button.classList.remove('show');
    }
  });

  button.addEventListener('click', () => {
    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  });
}

// Progress Bar
class ProgressBar {
  constructor() {
    this.bar = this.createBar();
  }

  createBar() {
    const progressBar = document.createElement('div');
    progressBar.className = 'progress-bar';
    progressBar.innerHTML = '<div class="progress-bar-fill"></div>';
    document.body.appendChild(progressBar);
    return progressBar;
  }

  show() {
    this.bar.classList.add('active');
    const fill = this.bar.querySelector('.progress-bar-fill');
    fill.style.width = '0%';
  }

  update(percent) {
    const fill = this.bar.querySelector('.progress-bar-fill');
    fill.style.width = `${percent}%`;
  }

  hide() {
    const fill = this.bar.querySelector('.progress-bar-fill');
    fill.style.width = '100%';
    setTimeout(() => {
      this.bar.classList.remove('active');
      fill.style.width = '0%';
    }, 300);
  }
}

const progressBar = new ProgressBar();

// Password Strength Checker
function checkPasswordStrength(password) {
  let strength = 0;
  if (password.length >= 8) strength++;
  if (password.length >= 12) strength++;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) strength++;
  if (/\d/.test(password)) strength++;
  if (/[^a-zA-Z0-9]/.test(password)) strength++;

  if (strength <= 2) return 'weak';
  if (strength <= 4) return 'medium';
  return 'strong';
}

function setupPasswordStrength(inputId) {
  const input = document.getElementById(inputId);
  if (!input) return;

  const indicator = document.createElement('div');
  indicator.className = 'password-strength';
  indicator.innerHTML = `
    <div class="strength-bar">
      <div class="strength-bar-fill"></div>
    </div>
    <div class="strength-text"></div>
  `;
  input.parentElement.appendChild(indicator);

  input.addEventListener('input', () => {
    if (input.value.length === 0) {
      indicator.classList.remove('active');
      return;
    }

    indicator.classList.add('active');
    const strength = checkPasswordStrength(input.value);
    indicator.className = `password-strength active strength-${strength}`;
    
    const texts = {
      weak: 'Weak password',
      medium: 'Medium password',
      strong: 'Strong password'
    };
    indicator.querySelector('.strength-text').textContent = texts[strength];
  });
}

// Form Validation
function validateField(input, rules) {
  const value = input.value.trim();
  const formGroup = input.closest('.form-group');
  
  // Remove existing messages
  const existingError = formGroup.querySelector('.field-error');
  const existingSuccess = formGroup.querySelector('.field-success');
  if (existingError) existingError.remove();
  if (existingSuccess) existingSuccess.remove();
  
  formGroup.classList.remove('error', 'success');

  // Required check
  if (rules.required && !value) {
    formGroup.classList.add('error');
    const error = document.createElement('div');
    error.className = 'field-error';
    error.innerHTML = `<span>✕</span> This field is required`;
    formGroup.appendChild(error);
    return false;
  }

  // Email validation
  if (rules.email && value) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(value)) {
      formGroup.classList.add('error');
      const error = document.createElement('div');
      error.className = 'field-error';
      error.innerHTML = `<span>✕</span> Please enter a valid email`;
      formGroup.appendChild(error);
      return false;
    }
  }

  // Min length
  if (rules.minLength && value.length < rules.minLength) {
    formGroup.classList.add('error');
    const error = document.createElement('div');
    error.className = 'field-error';
    error.innerHTML = `<span>✕</span> Must be at least ${rules.minLength} characters`;
    formGroup.appendChild(error);
    return false;
  }

  // Success state
  if (value) {
    formGroup.classList.add('success');
    const success = document.createElement('div');
    success.className = 'field-success';
    success.innerHTML = `<span>✓</span> Looks good`;
    formGroup.appendChild(success);
  }

  return true;
}

// Ripple Effect
function createRipple(event) {
  const button = event.currentTarget;
  const ripple = document.createElement('span');
  const rect = button.getBoundingClientRect();
  const size = Math.max(rect.width, rect.height);
  const x = event.clientX - rect.left - size / 2;
  const y = event.clientY - rect.top - size / 2;

  ripple.style.cssText = `
    position: absolute;
    width: ${size}px;
    height: ${size}px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.6);
    left: ${x}px;
    top: ${y}px;
    transform: scale(0);
    animation: ripple 0.6s ease-out;
    pointer-events: none;
  `;

  const existingRipple = button.querySelector('.ripple');
  if (existingRipple) existingRipple.remove();
  ripple.className = 'ripple';
  button.appendChild(ripple);

  setTimeout(() => ripple.remove(), 600);
}

// Add ripple style to document
const rippleStyle = document.createElement('style');
rippleStyle.textContent = `
  @keyframes ripple {
    to {
      transform: scale(4);
      opacity: 0;
    }
  }
`;
document.head.appendChild(rippleStyle);

// Smooth Scroll for Anchor Links
function setupSmoothScroll() {
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
      const href = this.getAttribute('href');
      if (href === '#') return;
      
      e.preventDefault();
      const target = document.querySelector(href);
      if (target) {
        target.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }
    });
  });
}

// Loading Skeleton
function createSkeleton(type = 'card') {
  if (type === 'card') {
    return `
      <div class="skeleton-card">
        <div class="skeleton skeleton-title"></div>
        <div class="skeleton skeleton-text"></div>
        <div class="skeleton skeleton-text"></div>
        <div class="skeleton skeleton-text"></div>
      </div>
    `;
  }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
  initScrollToTop();
  setupSmoothScroll();
  setupPasswordStrength('password');
  
  // Add ripple effect to all buttons
  document.querySelectorAll('.btn, button').forEach(button => {
    button.addEventListener('click', createRipple);
  });

  // Fade in animations for cards
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.style.opacity = '1';
        entry.target.style.transform = 'translateY(0)';
      }
    });
  }, { threshold: 0.1 });

  document.querySelectorAll('.feature-card, .stat-card, .request-card').forEach(card => {
    observer.observe(card);
  });

  // Feature modal wiring
  const featureDetails = {
    lightning: {
      title: 'Lightning Fast',
      points: [
        'Submit a complete request in under 2 minutes with guided steps.',
        'Auto-fill repeat info for returning residents.',
        'Instant confirmation and request ID so you know it went through.'
      ],
      cta: '/auth/register'
    },
    tracking: {
      title: 'Real-Time Tracking',
      points: [
        'Live status updates from pending to ready-for-pickup.',
        'Email or in-app notifications for every status change.',
        'See expected timelines and pickup readiness at a glance.'
      ],
      cta: '/dashboard'
    },
    security: {
      title: 'Bank-Level Security',
      points: [
        'Encrypted transport and secure sessions for every request.',
        'Verified barangay-side processing; no data selling, ever.',
        'Audit-ready trails so admins and residents can trust the log.'
      ],
      cta: '/auth/register'
    },
    mobile: {
      title: 'Mobile Friendly',
      points: [
        'Optimized for phones, tablets, and desktops—no pinching or zoom.',
        'Fast loads on slow networks with lightweight assets.',
        'Add to home screen and stay signed in securely.'
      ],
      cta: '/auth/register'
    },
    hassle: {
      title: 'Zero Hassle',
      points: [
        'Skip the line—apply, track, and receive updates from home.',
        'Pickup scheduling built-in so you choose the time.',
        'Delivery/email options when you can’t visit in person.'
      ],
      cta: '/auth/register'
    },
    user: {
      title: 'User Focused',
      points: [
        'Clear steps, inline validation, and tooltips to prevent errors.',
        'Accessible colors, larger tap targets, and smooth animations.',
        'Support pathways for questions right where you need them.'
      ],
      cta: '/auth/register'
    }
  };

  function openFeatureModal(key) {
    const data = featureDetails[key];
    if (!data) return;
    const modal = document.getElementById('featureModal');
    const titleEl = document.getElementById('featureModalTitle');
    const bodyEl = document.getElementById('featureModalBody');
    const ctaEl = document.getElementById('featurePrimaryCta');

    titleEl.textContent = data.title;
    bodyEl.innerHTML = `<ul class="feature-points">${data.points.map(p => `<li>${p}</li>`).join('')}</ul>`;
    ctaEl.href = data.cta || '/auth/register';

    modal.style.display = 'flex';
  }

  window.closeFeatureModal = function() {
    const modal = document.getElementById('featureModal');
    if (modal) modal.style.display = 'none';
  };

  document.querySelectorAll('.feature-link').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const key = link.getAttribute('data-feature');
      openFeatureModal(key);
    });
  });

  // Testimonials slider
  const testimonials = [
    { name: 'Juan Dela Cruz', role: 'Resident', initials: 'JD', rating: 5, text: 'So convenient! I requested my barangay clearance from home and picked it up the next day. No more waiting in long lines!' },
    { name: 'Maria Santos', role: 'Business Owner', initials: 'MS', rating: 5, text: 'The tracking feature is amazing! I knew exactly when my certificate was ready. Very professional system.' },
    { name: 'Jose Reyes', role: 'Senior Citizen', initials: 'JR', rating: 5, text: "Easy to use even for someone like me who isn't tech-savvy. Great service for our community!" },
    { name: 'Liza Ramos', role: 'Nurse', initials: 'LR', rating: 5, text: 'I applied during a busy shift and still finished in minutes. The reminders kept me on track.' },
    { name: 'Mark Villanueva', role: 'Freelancer', initials: 'MV', rating: 5, text: 'Finally a government service that feels modern. Smooth experience end-to-end.' },
    { name: 'Ana Dizon', role: 'Parent', initials: 'AD', rating: 5, text: 'Pickup scheduling is gold. I chose a time that fit my kids’ school run and was in and out.' }
  ];

  const track = document.getElementById('testimonialTrack');
  const dotsContainer = document.getElementById('testimonialDots');
  const prevBtn = document.querySelector('.testimonial-nav.prev');
  const nextBtn = document.querySelector('.testimonial-nav.next');

  function renderTestimonials() {
    if (!track) return;
    track.innerHTML = testimonials.map(t => `
      <div class="testimonial-card">
        <div class="testimonial-rating">${'⭐'.repeat(t.rating)}</div>
        <p class="testimonial-text">"${t.text}"</p>
        <div class="testimonial-author">
          <div class="author-avatar">${t.initials}</div>
          <div>
            <div class="author-name">${t.name}</div>
            <div class="author-role">${t.role}</div>
          </div>
        </div>
      </div>
    `).join('');

    if (dotsContainer) {
      dotsContainer.innerHTML = testimonials.map((_, idx) => `<button class="testimonial-dot" data-idx="${idx}" aria-label="Go to testimonial ${idx + 1}"></button>`).join('');
      dotsContainer.querySelectorAll('.testimonial-dot').forEach(dot => {
        dot.addEventListener('click', () => scrollToIndex(parseInt(dot.dataset.idx, 10)));
      });
    }
  }

  let currentIndex = 0;

function updateTransform() {
    if (!track) return;
    const gap = parseInt(window.getComputedStyle(track).columnGap || window.getComputedStyle(track).gap || '20', 10);
    const card = track.children[0];
    if (!card) return;
    const cardWidth = card.getBoundingClientRect().width;
    const offset = currentIndex * (cardWidth + gap);
    track.style.transform = `translateX(-${offset}px)`;
    updateDots();
  }

  function scrollToIndex(idx) {
    const cards = track?.children;
    if (!cards || !cards[idx]) return;
    currentIndex = idx;
    updateTransform();
  }

  function updateDots() {
    if (!dotsContainer) return;
    dotsContainer.querySelectorAll('.testimonial-dot').forEach((dot, i) => {
      dot.classList.toggle('active', i === currentIndex);
    });
  }

  function nextSlide() {
    currentIndex = (currentIndex + 1) % testimonials.length;
    updateTransform();
  }

  function prevSlide() {
    currentIndex = (currentIndex - 1 + testimonials.length) % testimonials.length;
    updateTransform();
  }

  renderTestimonials();
  updateDots();
  updateTransform();

  let autoSlide = setInterval(nextSlide, 5000);

  function resetAuto() {
    clearInterval(autoSlide);
    autoSlide = setInterval(nextSlide, 5000);
  }

  if (nextBtn) nextBtn.addEventListener('click', () => { nextSlide(); resetAuto(); });
  if (prevBtn) prevBtn.addEventListener('click', () => { prevSlide(); resetAuto(); });
  if (track) track.addEventListener('wheel', resetAuto);

  window.addEventListener('resize', () => {
    updateTransform();
  });
});

// Enhanced Fetch with Progress Bar
async function fetchWithProgress(url, options = {}) {
  progressBar.show();
  progressBar.update(30);
  
  try {
    const response = await fetch(url, options);
    progressBar.update(70);
    
    // Check content type before parsing
    const contentType = response.headers.get('content-type');
    let data;
    
    if (contentType && contentType.includes('application/json')) {
      data = await response.json();
    } else {
      // For non-JSON responses, return text
      const text = await response.text();
      data = { message: text, status: response.status };
    }
    
    progressBar.update(100);
    progressBar.hide();
    
    if (!response.ok) {
      return { success: false, error: data.error || data.message || 'Request failed', data };
    }
    
    return { success: true, data };
  } catch (error) {
    progressBar.hide();
    return { success: false, error: error.message || 'Network error' };
  }
}

// Confirmation Modal
function showConfirmModal(title, message, onConfirm) {
  return new Promise((resolve) => {
    const confirmed = confirm(`${title}\n\n${message}`);
    if (confirmed && onConfirm) {
      onConfirm();
    }
    resolve(confirmed);
  });
}

// Export for use in other scripts
window.toast = toast;
window.progressBar = progressBar;
window.validateField = validateField;
window.fetchWithProgress = fetchWithProgress;
window.showConfirmModal = showConfirmModal;
window.createSkeleton = createSkeleton;
