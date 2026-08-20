/**
 * Generates unique per-business mock fixtures from prompt context.
 * Not a fixed category template — data is seeded from app name + prompt.
 */
(function (global) {
  'use strict';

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

  function servicesForCategory(category, seed) {
    const catalog = {
      'Beauty & Wellness': [
        { id: 'svc-1', name: 'Hair Styling', durationMin: 45, price: 599 },
        { id: 'svc-2', name: 'Spa Therapy', durationMin: 60, price: 1299 },
        { id: 'svc-3', name: 'Manicure', durationMin: 30, price: 399 },
      ],
      'Food & Beverage': [
        { id: 'svc-1', name: 'Table Reservation', durationMin: 90, price: 0 },
        { id: 'svc-2', name: 'Chef Tasting Menu', durationMin: 120, price: 2499 },
        { id: 'svc-3', name: 'Private Dining', durationMin: 150, price: 4999 },
      ],
      Fitness: [
        { id: 'svc-1', name: 'Personal Training', durationMin: 60, price: 999 },
        { id: 'svc-2', name: 'Group Class', durationMin: 45, price: 399 },
        { id: 'svc-3', name: 'Nutrition Consult', durationMin: 30, price: 699 },
      ],
      Healthcare: [
        { id: 'svc-1', name: 'General Consultation', durationMin: 30, price: 799 },
        { id: 'svc-2', name: 'Follow-up Visit', durationMin: 20, price: 499 },
        { id: 'svc-3', name: 'Health Checkup', durationMin: 45, price: 1499 },
      ],
      Education: [
        { id: 'svc-1', name: '1:1 Coaching Session', durationMin: 60, price: 1499 },
        { id: 'svc-2', name: 'Group Workshop', durationMin: 90, price: 799 },
        { id: 'svc-3', name: 'Assessment Call', durationMin: 30, price: 0 },
      ],
      Retail: [
        { id: 'svc-1', name: 'In-store Styling', durationMin: 30, price: 0 },
        { id: 'svc-2', name: 'Personal Shopping', durationMin: 60, price: 499 },
        { id: 'svc-3', name: 'VIP Fitting', durationMin: 45, price: 299 },
      ],
      'Business Services': [
        { id: 'svc-1', name: 'Discovery Call', durationMin: 30, price: 0 },
        { id: 'svc-2', name: 'Strategy Session', durationMin: 60, price: 1999 },
        { id: 'svc-3', name: 'Implementation Review', durationMin: 45, price: 1499 },
      ],
      'Field Services': [
        { id: 'svc-1', name: 'AC Installation', durationMin: 120, price: 2499 },
        { id: 'svc-2', name: 'Duct Cleaning', durationMin: 90, price: 1799 },
        { id: 'svc-3', name: 'Emergency Repair', durationMin: 60, price: 999 },
      ],
    };

    const base = catalog[category] || catalog['Business Services'];
    const suffix = seed % 97;
    return base.map((item, index) => ({
      ...item,
      id: `svc-${index + 1}-${suffix}`,
      price: item.price + (suffix % 7) * 50,
    }));
  }

  function staffForServices(services, seed) {
    const names = ['Aisha', 'Rohan', 'Meera', 'Arjun', 'Sneha', 'Vikram', 'Kavya', 'Dev'];
    return services.slice(0, 2).map((service, index) => ({
      id: `staff-${index + 1}`,
      name: seededPick(names, seed, index + 3),
      services: [service.id],
    }));
  }

  function customersForBusiness(appName, seed) {
    const first = ['Rahul', 'Priya', 'Amit', 'Neha', 'Karan', 'Divya', 'Sanjay', 'Ananya'];
    const last = ['Sharma', 'Patel', 'Iyer', 'Gupta', 'Reddy', 'Nair', 'Singh', 'Das'];
    return Array.from({ length: 4 }, (_, index) => ({
      id: `cust-${index + 1}`,
      name: `${seededPick(first, seed, index)} ${seededPick(last, seed, index + 5)}`,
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
        status: index === 0 ? 'confirmed' : 'pending',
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
    const seed = hashString(`${appName}|${prompt}|${category}`);

    const services = servicesForCategory(category, seed);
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
        source: 'zappora-preview-runtime',
      },
    };
  }

  global.ZapporaPreviewMockData = {
    buildDataset,
    inferCategory,
    hashString,
  };
})(typeof window !== 'undefined' ? window : globalThis);
