/**
 * Session-scoped mock fixtures seeded from app name + prompt + domain pack.
 * Layer 2 data — unique per business, stable API contracts.
 */
(function (global) {
  'use strict';

  const FIRST_NAMES = ['Rahul', 'Priya', 'Amit', 'Neha', 'Karan', 'Divya', 'Sanjay', 'Ananya', 'Ishaan', 'Pooja', 'Arjun', 'Meera'];
  const LAST_NAMES = ['Sharma', 'Patel', 'Iyer', 'Gupta', 'Reddy', 'Nair', 'Singh', 'Das', 'Kapoor', 'Menon'];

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
    if (lower.includes('hvac') || lower.includes('labour') || lower.includes('labor') || lower.includes('technician') || lower.includes('plumb')) return 'Field Services';
    if (lower.includes('restaurant') || lower.includes('food') || lower.includes('cafe') || lower.includes('dining')) return 'Food & Beverage';
    if (lower.includes('salon') || lower.includes('spa') || lower.includes('beauty') || lower.includes('purple') || lower.includes('zary')) return 'Beauty & Wellness';
    if (lower.includes('clinic') || lower.includes('health') || lower.includes('doctor') || lower.includes('dental')) return 'Healthcare';
    if (lower.includes('gym') || lower.includes('fitness') || lower.includes('yoga') || lower.includes('crossfit')) return 'Fitness';
    if (lower.includes('retail') || lower.includes('store') || lower.includes('shop') || lower.includes('boutique')) return 'Retail';
    if (lower.includes('coach') || lower.includes('tutor') || lower.includes('education') || lower.includes('academy')) return 'Education';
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

  function resolvePack(category) {
    return global.ZapporaPreviewDomainPacks?.resolve(category) || null;
  }

  function buildServices(prompt, category, seed) {
    const pack = resolvePack(category);
    const keywords = extractPromptKeywords(prompt);

    if (pack?.serviceTemplates?.length) {
      return pack.serviceTemplates.map((template, index) => {
        const priceBump = (seed % 5) * 50 + index * 100;
        let name = template.name;
        if (keywords.length && index === 0) {
          const kw = keywords[seed % keywords.length];
          name = `${template.name.split(' ')[0]} ${kw.charAt(0).toUpperCase()}${kw.slice(1)}`.slice(0, 48);
        }
        return {
          id: `svc-${template.id}-${seed % 1000}`,
          name,
          durationMin: template.durationMin,
          price: Math.max(0, Math.round((template.basePrice + priceBump) / 50) * 50),
          category,
          popular: index === 0 || index === 1,
        };
      });
    }

    const basePrice = 399 + (seed % 7) * 100;
    const durations = [30, 45, 60, 90];
    return [0, 1, 2].map((index) => ({
      id: `svc-${index + 1}-${seed % 1000}`,
      name: `Premium Service ${index + 1}`,
      durationMin: durations[(seed + index) % durations.length],
      price: Math.round((basePrice + index * 250) / 50) * 50,
      category,
      popular: index === 0,
    }));
  }

  function staffForServices(services, category, seed) {
    const pack = resolvePack(category);
    const role = pack?.staffSingular || 'Specialist';
    const count = Math.min(4, Math.max(2, services.length));

    return Array.from({ length: count }, (_, index) => ({
      id: `staff-${index + 1}`,
      name: `${seededPick(FIRST_NAMES, seed, index + 3)} ${seededPick(LAST_NAMES, seed, index + 7)}`,
      role,
      services: services.slice(index, index + 2).map((s) => s.id),
      rating: (4.2 + ((seed + index) % 8) / 10).toFixed(1),
    }));
  }

  function customersForBusiness(seed) {
    return Array.from({ length: 6 }, (_, index) => ({
      id: `cust-${index + 1}`,
      name: `${seededPick(FIRST_NAMES, seed, index)} ${seededPick(LAST_NAMES, seed, index + 5)}`,
      phone: `+91 98${String(10000000 + ((seed + index * 131) % 89999999)).slice(0, 8)}`,
      visits: 1 + ((seed + index) % 12),
      lastVisit: new Date(Date.now() - index * 86400000 * 3).toISOString(),
    }));
  }

  function buildBookings(services, customers, seed) {
    const now = new Date();
    const day = 24 * 60 * 60 * 1000;
    return customers.slice(0, 4).map((customer, index) => {
      const service = services[index % services.length];
      const start = new Date(now.getTime() + (index + 1) * day);
      start.setHours(10 + index, 0, 0, 0);
      return {
        id: `book-${index + 1}-${seed % 1000}`,
        customer: customer.name,
        customerId: customer.id,
        serviceId: service.id,
        serviceName: service.name,
        staffId: `staff-${(index % 2) + 1}`,
        start: start.toISOString(),
        status: index === 0 ? 'confirmed' : index === 1 ? 'pending' : 'confirmed',
        amount: service.price,
        paymentStatus: index === 1 ? 'pending' : 'paid',
      };
    });
  }

  function buildPlans(category, seed) {
    const tiers = [
      { id: 'starter', name: 'Starter', multiplier: 1, features: ['Online booking', 'Email reminders', 'Basic dashboard'] },
      { id: 'growth', name: 'Growth', multiplier: 2.2, features: ['Everything in Starter', 'CRM contacts', 'WhatsApp alerts', 'Staff scheduling'] },
      { id: 'scale', name: 'Scale', multiplier: 3.8, features: ['Everything in Growth', 'UPI payments', 'Analytics', 'Role management'] },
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

  function buildNotifications(seed) {
    return [
      { id: 'n1', title: 'New booking confirmed', read: false, time: new Date().toISOString() },
      { id: 'n2', title: 'Payment received via UPI', read: true, time: new Date(Date.now() - 3600000).toISOString() },
      { id: 'n3', title: 'Weekly summary ready', read: true, time: new Date(Date.now() - 86400000).toISOString() },
    ].map((n, i) => ({ ...n, id: `notif-${i + 1}-${seed % 100}` }));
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
    const pack = resolvePack(category);

    const services = buildServices(prompt, category, seed);
    const staff = staffForServices(services, category, seed);
    const customers = customersForBusiness(seed);
    const bookings = buildBookings(services, customers, seed);
    const plans = buildPlans(category, seed);
    const notifications = buildNotifications(seed);
    const revenue = bookings.reduce((sum, item) => sum + (item.amount || 0), 0);

    return {
      sessionId: config.jobId || `preview-${seed}`,
      business: {
        name: appName,
        category,
        packId: pack?.id || 'business',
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
      notifications,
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
        packVersion: pack?.id || 'business',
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
