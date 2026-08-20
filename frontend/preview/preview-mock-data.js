/**
 * Session-scoped mock fixtures seeded from app name + prompt.
 * Not a visible template — data varies per business while API contracts stay stable.
 */
(function (global) {
  'use strict';

  const FIRST_NAMES = ['Rahul', 'Priya', 'Amit', 'Neha', 'Karan', 'Divya', 'Sanjay', 'Ananya', 'Ishaan', 'Pooja', 'Arjun', 'Meera'];
  const LAST_NAMES = ['Sharma', 'Patel', 'Iyer', 'Gupta', 'Reddy', 'Nair', 'Singh', 'Das', 'Kapoor', 'Menon'];
  const SERVICE_VERBS = ['Premium', 'Express', 'Signature', 'Classic', 'Elite', 'Essential', 'Pro', 'Custom'];
  const SERVICE_NOUNS = ['Session', 'Consultation', 'Package', 'Service', 'Experience', 'Plan', 'Visit', 'Care'];

  function hashString(value) {
    let hash = 2166136261;
    const text = String(value || 'zappora');
    for (let i = 0; i < text.length; i += 1) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 16777619);
    }
    return hash >>> 0;
  }

  function seededPick(list, seed, offset) {
    if (!list.length) return '';
    return list[(seed + offset) % list.length];
  }

  function inferCategory(prompt) {
    const lower = String(prompt || '').toLowerCase();
    if (lower.includes('hvac') || lower.includes('labour') || lower.includes('labor') || lower.includes('technician')) return 'Field Services';
    if (lower.includes('restaurant') || lower.includes('food') || lower.includes('cafe')) return 'Food & Beverage';
    if (lower.includes('salon') || lower.includes('spa') || lower.includes('beauty')) return 'Beauty & Wellness';
    if (lower.includes('clinic') || lower.includes('health') || lower.includes('doctor')) return 'Healthcare';
    if (lower.includes('gym') || lower.includes('fitness') || lower.includes('yoga')) return 'Fitness';
    if (lower.includes('retail') || lower.includes('store') || lower.includes('shop')) return 'Retail';
    if (lower.includes('coach') || lower.includes('tutor') || lower.includes('education')) return 'Education';
    return 'Business Services';
  }

  function extractPromptKeywords(prompt) {
    const stop = new Set(['a', 'an', 'the', 'for', 'and', 'with', 'my', 'our', 'app', 'business', 'website', 'online', 'platform']);
    return String(prompt || '')
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, ' ')
      .split(/\s+/)
      .filter((word) => word.length > 2 && !stop.has(word))
      .slice(0, 6);
  }

  function buildServiceName(seed, index, keywords) {
    if (keywords.length) {
      const keyword = keywords[(seed + index) % keywords.length];
      const label = keyword.charAt(0).toUpperCase() + keyword.slice(1);
      return `${seededPick(SERVICE_VERBS, seed, index)} ${label}`;
    }
    return `${seededPick(SERVICE_VERBS, seed, index)} ${seededPick(SERVICE_NOUNS, seed, index + 3)}`;
  }

  function buildServices(prompt, category, seed) {
    const keywords = extractPromptKeywords(prompt);
    const basePrice = 399 + (seed % 7) * 100;
    const durations = [30, 45, 60, 90];

    return [0, 1, 2].map((index) => {
      const name = buildServiceName(seed, index, keywords);
      const price = basePrice + index * (250 + (seed % 5) * 50);
      return {
        id: `svc-${index + 1}-${seed % 1000}`,
        name: category === 'Fitness' && index === 0 ? 'Personal Training' : name,
        durationMin: durations[(seed + index) % durations.length],
        price: Math.round(price / 50) * 50,
      };
    });
  }

  function staffForServices(services, seed) {
    return services.slice(0, 2).map((service, index) => ({
      id: `staff-${index + 1}`,
      name: `${seededPick(FIRST_NAMES, seed, index + 3)} ${seededPick(LAST_NAMES, seed, index + 7)}`,
      services: [service.id],
    }));
  }

  function customersForBusiness(appName, seed) {
    return Array.from({ length: 4 }, (_, index) => ({
      id: `cust-${index + 1}`,
      name: `${seededPick(FIRST_NAMES, seed, index)} ${seededPick(LAST_NAMES, seed, index + 5)}`,
      phone: `+91 98${String(10000000 + ((seed + index * 131) % 89999999)).slice(0, 8)}`,
    }));
  }

  function buildBookings(services, customers, seed) {
    const now = new Date();
    const day = 24 * 60 * 60 * 1000;
    return customers.slice(0, 3).map((customer, index) => {
      const service = services[index % services.length];
      const start = new Date(now.getTime() + (index + 1) * day);
      start.setHours(10 + index, 0, 0, 0);
      return {
        id: `book-${index + 1}-${seed % 1000}`,
        customer: customer.name,
        customerId: customer.id,
        serviceId: service.id,
        serviceName: service.name,
        start: start.toISOString(),
        status: index === 0 ? 'confirmed' : index === 1 ? 'pending' : 'confirmed',
        amount: service.price,
      };
    });
  }

  function buildPlans(category, seed) {
    const tiers = [
      { id: 'starter', name: 'Starter', multiplier: 1, features: ['Online booking', 'Email reminders', 'Basic dashboard'] },
      { id: 'growth', name: 'Growth', multiplier: 2.2, features: ['Everything in Starter', 'CRM contacts', 'WhatsApp alerts', 'Staff scheduling'] },
      { id: 'scale', name: 'Scale', multiplier: 3.8, features: ['Everything in Growth', 'Payments', 'Analytics', 'Role management'] },
    ];
    const base = category === 'Healthcare' ? 1499 : category === 'Food & Beverage' ? 999 : 799;
    return tiers.map((tier, index) => ({
      ...tier,
      id: `${tier.id}-${seed % 100}`,
      price: Math.round((base * tier.multiplier) / 100) * 100,
      period: 'month',
      popular: index === 1,
    }));
  }

  function slugify(name) {
    return String(name || 'mybusiness')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '')
      .slice(0, 16) || 'mybusiness';
  }

  function buildDataset(config) {
    const appName = config.appName || config.businessConfiguration?.businessName || 'My Business';
    const prompt = config.prompt || '';
    const color = config.color || '#8a3293';
    const category = config.businessConfiguration?.businessCategory || inferCategory(prompt);
    const seed = hashString(`${appName}|${prompt}`);

    const services = buildServices(prompt, category, seed);
    const staff = staffForServices(services, seed);
    const customers = customersForBusiness(appName, seed);
    const bookings = buildBookings(services, customers, seed);
    const plans = buildPlans(category, seed);
    const revenue = bookings.reduce((sum, item) => sum + (item.amount || 0), 0);

    return {
      sessionId: config.jobId || `preview-${seed}`,
      business: {
        name: appName,
        category,
        color,
        timezone: 'Asia/Kolkata',
        currency: 'INR',
        locale: 'en-IN',
      },
      users: [
        { id: 'owner-1', role: 'owner', email: `admin@${slugify(appName)}.in`, name: 'Business Admin', password: 'demo' },
        { id: 'staff-1', role: 'staff', email: `staff@${slugify(appName)}.in`, name: staff[0]?.name || 'Staff Member', password: 'demo' },
        ...customers.slice(0, 2).map((customer, index) => ({
          id: `customer-user-${index + 1}`,
          role: 'customer',
          email: `${customer.name.toLowerCase().replace(/\s+/g, '.')}@customer.in`,
          name: customer.name,
          password: 'demo',
        })),
      ],
      services,
      staff,
      customers,
      bookings,
      plans,
      dashboard: {
        todayBookings: bookings.filter((b) => b.status === 'confirmed').length,
        pendingBookings: bookings.filter((b) => b.status === 'pending').length,
        activeCustomers: customers.length,
        monthlyRevenue: revenue + 12400 + (seed % 5000),
        recentActivity: bookings.map((b) => ({
          id: b.id,
          label: `${b.customer} booked ${b.serviceName}`,
          time: b.start,
        })),
      },
      subscription: null,
      auth: { user: null, token: null },
      meta: {
        seededAt: new Date().toISOString(),
        previewMode: true,
        seed,
        source: 'zappora-preview-runtime',
      },
    };
  }

  global.ZapporaPreviewMockData = {
    buildDataset,
    inferCategory,
    hashString,
    extractPromptKeywords,
  };
})(typeof window !== 'undefined' ? window : globalThis);
