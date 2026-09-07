/**
 * Zappora Production Domain Packs — role-based navigation per vertical.
 */
(function (global) {
  'use strict';

  const ADMIN_NAV = [
    { id: 'dashboard', label: 'Dashboard', icon: '▦' },
    { id: 'members', label: 'Members', icon: '👥', roles: ['admin'] },
    { id: 'trainers', label: 'Trainers', icon: '🏋', roles: ['admin'] },
    { id: 'classes', label: 'Classes & Schedule', icon: '📅' },
    { id: 'bookings', label: 'Bookings', icon: '📋' },
    { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
    { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
    { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
  ];

  const TRAINER_NAV = [
    { id: 'dashboard', label: 'My Schedule', icon: '▦' },
    { id: 'members', label: 'My Members', icon: '👥' },
    { id: 'workouts', label: 'Workout Plans', icon: '💪' },
    { id: 'attendance', label: 'Attendance', icon: '✓' },
    { id: 'classes', label: 'Classes', icon: '📅' },
    { id: 'bookings', label: 'Bookings', icon: '📋' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Dashboard', icon: '▦' },
    { id: 'bookings', label: 'My Sessions', icon: '📅' },
    { id: 'membership', label: 'Membership', icon: '💳' },
    { id: 'workouts', label: 'Workout Plans', icon: '💪' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const PACKS = {
    Fitness: {
      id: 'fitness',
      bookingSingular: 'Session',
      bookingPlural: 'Sessions',
      serviceSingular: 'Class',
      servicePlural: 'Classes',
      staffSingular: 'Trainer',
      staffPlural: 'Trainers',
      customerSingular: 'Member',
      bookCta: 'Book a session',
      adminEyebrow: 'Gym Admin',
      kpis: {
        today: "Today's check-ins",
        pending: 'Pending renewals',
        customers: 'Active members',
        revenue: 'Monthly revenue',
      },
      roles: {
        admin: ADMIN_NAV,
        trainer: TRAINER_NAV,
        customer: CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Business Owner' },
        trainer: { emailSuffix: 'trainer', password: 'Trainer@123', label: 'Gym Trainer' },
        customer: { emailSuffix: 'member', password: 'Member@123', label: 'Gym Member' },
      },
    },
    'Beauty & Wellness': {
      id: 'beauty',
      bookingSingular: 'Appointment',
      bookingPlural: 'Appointments',
      serviceSingular: 'Service',
      servicePlural: 'Services',
      staffSingular: 'Stylist',
      staffPlural: 'Team',
      customerSingular: 'Client',
      bookCta: 'Book appointment',
      adminEyebrow: 'Salon Admin',
      kpis: { today: "Today's appointments", pending: 'Pending', customers: 'Active clients', revenue: 'Monthly revenue' },
      roles: { admin: ADMIN_NAV, trainer: TRAINER_NAV, customer: CUSTOMER_NAV },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Salon Owner' },
        trainer: { emailSuffix: 'stylist', password: 'Trainer@123', label: 'Stylist' },
        customer: { emailSuffix: 'client', password: 'Member@123', label: 'Client' },
      },
    },
    default: {
      id: 'business',
      bookingSingular: 'Booking',
      bookingPlural: 'Bookings',
      serviceSingular: 'Service',
      servicePlural: 'Services',
      staffSingular: 'Staff',
      staffPlural: 'Team',
      customerSingular: 'Customer',
      bookCta: 'Get started',
      adminEyebrow: 'Admin',
      kpis: { today: "Today's bookings", pending: 'Pending', customers: 'Customers', revenue: 'Revenue' },
      roles: { admin: ADMIN_NAV, trainer: TRAINER_NAV, customer: CUSTOMER_NAV },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Admin' },
        trainer: { emailSuffix: 'staff', password: 'Trainer@123', label: 'Staff' },
        customer: { emailSuffix: 'user', password: 'Member@123', label: 'Customer' },
      },
    },
  };

  function slugify(name) {
    return String(name || 'business').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 16) || 'business';
  }

  const VERTICAL_ALIASES = {
    fitness: 'Fitness',
    gym: 'Fitness',
    health: 'Fitness',
    beauty: 'Beauty & Wellness',
    salon: 'Beauty & Wellness',
    spa: 'Beauty & Wellness',
    food: 'Food & Beverage',
    restaurant: 'Food & Beverage',
    healthcare: 'Healthcare',
    clinic: 'Healthcare',
    retail: 'Retail',
    education: 'Education',
    field: 'Field Services',
    business: 'Business Services',
  };

  function resolve(category, businessName) {
    const key = VERTICAL_ALIASES[String(category || '').toLowerCase()] || category || 'default';
    const pack = PACKS[key] || PACKS.default;
    const slug = slugify(businessName);
    const creds = pack.defaultCredentials || PACKS.default.defaultCredentials;
    return {
      ...pack,
      slug,
      defaultEmails: {
        admin: `${creds.admin.emailSuffix}@${slug}.in`,
        trainer: `${creds.trainer.emailSuffix}@${slug}.in`,
        customer: `${creds.customer.emailSuffix}@${slug}.in`,
      },
      defaultCredentials: creds,
    };
  }

  function navForRole(pack, role) {
    const normalized = role === 'owner' ? 'admin' : role === 'staff' || role === 'employee' ? 'trainer' : role;
    const nav = pack.roles?.[normalized] || pack.roles?.customer || CUSTOMER_NAV;
    return nav.filter((item) => !item.roles || item.roles.includes(normalized));
  }

  global.ZapporaProductionDomainPacks = { resolve, navForRole, PACKS };
})(typeof window !== 'undefined' ? window : globalThis);
