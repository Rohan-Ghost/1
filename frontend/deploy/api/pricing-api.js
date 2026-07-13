/**
 * Zappora Pricing API — plan definitions & pricing helpers.
 * Explore plan intentionally excluded from production catalog.
 */
(function (global) {
  'use strict';

  const PLATFORMS = [
    { id: 'web', label: 'Web', icon: 'web' },
    { id: 'android', label: 'Android', icon: 'android' },
    { id: 'ios', label: 'iOS', icon: 'ios' },
    { id: 'all', label: 'All Included', icon: 'all' },
  ];

  const PLANS = [
    {
      id: 'launch',
      name: 'Launch',
      tagline: 'Perfect for Freelancers & Small Businesses',
      price: 1499,
      currency: 'INR',
      priceLabel: '₹1,499',
      period: '/month',
      cta: 'Start 14-Day Free Trial',
      ctaVariant: 'primary',
      icon: 'rocket',
      features: [
        '1 Business',
        'Web App',
        'Android App Included*',
        'iOS App Included*',
        'Admin Dashboard',
        'Authentication',
        'Reports & Insights',
        'Custom Domain',
        'SSL Certificate',
        'AI Business Assistant (Fair Use)',
        'Email Support',
        'Regular Updates',
      ],
      platforms: ['web', 'android', 'ios'],
    },
    {
      id: 'growth',
      name: 'Growth',
      tagline: 'For Salons, Clinics, Restaurants, Gyms & Retail Stores',
      price: 2499,
      currency: 'INR',
      priceLabel: '₹2,499',
      period: '/month',
      cta: 'Start 14-Day Free Trial',
      ctaVariant: 'primary',
      icon: 'star',
      popular: true,
      featuresIntro: 'Everything in Launch, plus:',
      features: [
        'Up to 10 Staff Users',
        'Booking System',
        'CRM',
        'Inventory Management',
        'WhatsApp Integration',
        'Google Calendar',
        'Google Maps',
        'Marketing Campaign Generator',
        'Business Analytics',
        'AI Business Insights',
        'Priority Support',
      ],
      platforms: ['web', 'android', 'ios'],
    },
    {
      id: 'scale',
      name: 'Scale',
      tagline: 'For Growing Businesses & Multi-Branch',
      price: 4999,
      currency: 'INR',
      priceLabel: '₹4,999',
      period: '/month',
      cta: 'Start 14-Day Free Trial',
      ctaVariant: 'outline',
      icon: 'chart',
      featuresIntro: 'Everything in Growth, plus:',
      features: [
        'Multiple Branches',
        'Unlimited Staff Users',
        'Advanced Reports',
        'AI Automations',
        'Workflow Builder',
        'API Access',
        'Premium Templates',
        'Advanced Security',
        'White-label Options',
        'Dedicated Priority Support',
      ],
      platforms: ['web', 'android', 'ios'],
    },
    {
      id: 'enterprise',
      name: 'Enterprise',
      tagline: 'For Large Businesses & Enterprises',
      price: null,
      currency: 'INR',
      priceLabel: 'Custom Pricing',
      period: '',
      cta: 'Contact Sales',
      ctaVariant: 'outline',
      icon: 'crown',
      featuresIntro: 'Everything in Scale, plus:',
      features: [
        'Custom Integrations',
        'Private Deployments',
        'Advanced Account Manager',
        'SLA & Uptime Guarantee',
        'Advanced Compliance',
        'Onboarding & Training',
        'Migration Support',
        '24/7 Dedicated Support',
      ],
      platforms: ['web', 'android', 'ios'],
    },
  ];

  const PLATFORM_CHARGES = {
    title: 'Android & iOS Platform Charges',
    description:
      'Zappora includes app generation for Android & iOS. However, publishing to app stores requires developer accounts — these fees are paid by you directly to Google and Apple.',
    stores: [
      {
        id: 'google',
        name: 'Google Play Store (Android)',
        fee: '$25 (One-time)',
        note: 'One-time Developer Registration Fee',
      },
      {
        id: 'apple',
        name: 'Apple App Store (iOS)',
        fee: '$99 (Per Year)',
        note: 'Annual Developer Program Fee',
      },
    ],
    notes: [
      'Zappora does not charge extra fees for Android or iOS apps.',
      'These are standard third-party store fees required by Google & Apple.',
      'You only pay when you choose to publish your apps to the stores.',
    ],
  };

  const TRUST_ITEMS = [
    {
      id: 'trial',
      title: '14-Day Free Trial',
      subtitle: 'No credit card required',
      icon: 'shield-check',
    },
    {
      id: 'upgrade',
      title: 'Easy Upgrade',
      subtitle: 'Upgrade, downgrade or cancel anytime',
      icon: 'trending',
    },
    {
      id: 'guarantee',
      title: '30-Day Money Back Guarantee',
      subtitle: 'Not satisfied? Get a full refund within 30 days.',
      icon: 'badge',
    },
    {
      id: 'smb',
      title: 'Built for SMBs',
      subtitle: 'Designed for non-tech business owners.',
      icon: 'users',
    },
    {
      id: 'secure',
      title: 'Trusted & Secure',
      subtitle: 'Your data is encrypted and always protected.',
      icon: 'lock',
    },
  ];

  function formatPrice(amount, currency) {
    if (amount == null) return 'Custom Pricing';
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: currency || 'INR',
      maximumFractionDigits: 0,
    }).format(amount);
  }

  function getPlans(platform) {
    if (!platform || platform === 'all') return PLANS.slice();
    return PLANS.filter((plan) => plan.platforms.includes(platform));
  }

  function getPlanById(id) {
    return PLANS.find((p) => p.id === id) || null;
  }

  function getPlatforms() {
    return PLATFORMS.slice();
  }

  function getPlatformCharges() {
    return { ...PLATFORM_CHARGES, stores: PLATFORM_CHARGES.stores.slice(), notes: PLATFORM_CHARGES.notes.slice() };
  }

  function getTrustItems() {
    return TRUST_ITEMS.slice();
  }

  global.ZapporaPricingAPI = {
    PLANS,
    PLATFORMS,
    PLATFORM_CHARGES,
    TRUST_ITEMS,
    getPlans,
    getPlanById,
    getPlatforms,
    getPlatformCharges,
    getTrustItems,
    formatPrice,
  };
})(typeof window !== 'undefined' ? window : globalThis);
