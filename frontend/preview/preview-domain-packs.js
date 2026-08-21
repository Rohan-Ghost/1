/**
 * Zappora Preview Domain Packs — Layer 2 vertical semantics.
 * Shared runtime UI adapts labels, nav, KPIs, and booking flows per category.
 */
(function (global) {
  'use strict';

  const PACK_VERSION = '1.0.0';

  /** @typedef {{ id: string, label: string, icon: string, adminOnly?: boolean }} NavItem */
  /** @typedef {{ id: string, name: string, durationMin: number, basePrice: number }} ServiceTemplate */

  const DEFAULT_NAV = [
    { id: 'dashboard', label: 'Dashboard', icon: '▦' },
    { id: 'bookings', label: 'Bookings', icon: '📅' },
    { id: 'services', label: 'Services', icon: '✦', adminOnly: true },
    { id: 'customers', label: 'Customers', icon: '👥', adminOnly: true },
    { id: 'plans', label: 'Plans & Billing', icon: '💳' },
    { id: 'settings', label: 'Settings', icon: '⚙', adminOnly: true },
  ];

  const PACKS = {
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
      adminEyebrow: 'Salon admin',
      serviceTemplates: [
        { id: 'hair-cut', name: 'Signature Haircut', durationMin: 45, basePrice: 799 },
        { id: 'hair-color', name: 'Hair Colour & Treatment', durationMin: 90, basePrice: 2499 },
        { id: 'facial', name: 'Luxury Facial', durationMin: 60, basePrice: 1499 },
        { id: 'manicure', name: 'Manicure & Pedicure', durationMin: 75, basePrice: 999 },
        { id: 'spa', name: 'Spa Ritual Package', durationMin: 120, basePrice: 3499 },
      ],
      kpis: {
        today: "Today's appointments",
        pending: 'Pending requests',
        customers: 'Active clients',
        revenue: 'Monthly revenue',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay via UPI to confirm your salon appointment.',
    },
    Fitness: {
      id: 'fitness',
      bookingSingular: 'Session',
      bookingPlural: 'Sessions',
      serviceSingular: 'Class',
      servicePlural: 'Classes',
      staffSingular: 'Trainer',
      staffPlural: 'Coaches',
      customerSingular: 'Member',
      bookCta: 'Book a session',
      adminEyebrow: 'Studio admin',
      serviceTemplates: [
        { id: 'pt', name: 'Personal Training', durationMin: 60, basePrice: 1299 },
        { id: 'group', name: 'Group Fitness Class', durationMin: 45, basePrice: 499 },
        { id: 'yoga', name: 'Yoga Flow', durationMin: 60, basePrice: 599 },
        { id: 'crossfit', name: 'CrossFit WOD', durationMin: 50, basePrice: 699 },
      ],
      kpis: {
        today: "Today's sessions",
        pending: 'Waitlisted',
        customers: 'Active members',
        revenue: 'Monthly MRR',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Complete UPI payment to lock your training slot.',
    },
    'Food & Beverage': {
      id: 'food',
      bookingSingular: 'Reservation',
      bookingPlural: 'Reservations',
      serviceSingular: 'Experience',
      servicePlural: 'Menu highlights',
      staffSingular: 'Host',
      staffPlural: 'Team',
      customerSingular: 'Guest',
      bookCta: 'Reserve a table',
      adminEyebrow: 'Restaurant admin',
      serviceTemplates: [
        { id: 'dinner', name: 'Chef\'s Tasting Dinner', durationMin: 120, basePrice: 1999 },
        { id: 'lunch', name: 'Business Lunch Set', durationMin: 60, basePrice: 899 },
        { id: 'brunch', name: 'Weekend Brunch', durationMin: 90, basePrice: 1299 },
        { id: 'private', name: 'Private Dining Room', durationMin: 180, basePrice: 4999 },
      ],
      kpis: {
        today: "Today's covers",
        pending: 'Pending tables',
        customers: 'Regular guests',
        revenue: 'Monthly sales',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay advance via UPI to confirm your reservation.',
    },
    'Field Services': {
      id: 'field',
      bookingSingular: 'Job',
      bookingPlural: 'Jobs',
      serviceSingular: 'Service call',
      servicePlural: 'Services',
      staffSingular: 'Technician',
      staffPlural: 'Technicians',
      customerSingular: 'Customer',
      bookCta: 'Schedule a visit',
      adminEyebrow: 'Operations',
      serviceTemplates: [
        { id: 'inspection', name: 'Site Inspection', durationMin: 60, basePrice: 999 },
        { id: 'repair', name: 'Standard Repair Visit', durationMin: 90, basePrice: 1499 },
        { id: 'emergency', name: 'Emergency Call-out', durationMin: 120, basePrice: 2499 },
        { id: 'maintenance', name: 'Annual Maintenance', durationMin: 180, basePrice: 3999 },
      ],
      kpis: {
        today: "Today's jobs",
        pending: 'Awaiting dispatch',
        customers: 'Active accounts',
        revenue: 'Monthly billing',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay service fee via UPI to confirm dispatch.',
    },
    Healthcare: {
      id: 'healthcare',
      bookingSingular: 'Appointment',
      bookingPlural: 'Appointments',
      serviceSingular: 'Consultation',
      servicePlural: 'Consultations',
      staffSingular: 'Doctor',
      staffPlural: 'Practitioners',
      customerSingular: 'Patient',
      bookCta: 'Book consultation',
      adminEyebrow: 'Clinic admin',
      serviceTemplates: [
        { id: 'general', name: 'General Consultation', durationMin: 30, basePrice: 799 },
        { id: 'followup', name: 'Follow-up Visit', durationMin: 20, basePrice: 499 },
        { id: 'specialist', name: 'Specialist Consultation', durationMin: 45, basePrice: 1499 },
        { id: 'health-check', name: 'Full Health Check-up', durationMin: 60, basePrice: 2499 },
      ],
      kpis: {
        today: "Today's appointments",
        pending: 'Pending confirmations',
        customers: 'Registered patients',
        revenue: 'Monthly collections',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay consultation fee via UPI to confirm slot.',
    },
    Retail: {
      id: 'retail',
      bookingSingular: 'Order',
      bookingPlural: 'Orders',
      serviceSingular: 'Product',
      servicePlural: 'Catalogue',
      staffSingular: 'Associate',
      staffPlural: 'Team',
      customerSingular: 'Shopper',
      bookCta: 'Place order',
      adminEyebrow: 'Store admin',
      serviceTemplates: [
        { id: 'pickup', name: 'Store Pickup', durationMin: 15, basePrice: 0 },
        { id: 'styling', name: 'Personal Styling Session', durationMin: 45, basePrice: 999 },
        { id: 'bulk', name: 'Bulk Order Consultation', durationMin: 30, basePrice: 499 },
      ],
      kpis: {
        today: "Today's orders",
        pending: 'Pending fulfilment',
        customers: 'Active shoppers',
        revenue: 'Monthly GMV',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Complete UPI payment to confirm your order.',
    },
    Education: {
      id: 'education',
      bookingSingular: 'Session',
      bookingPlural: 'Sessions',
      serviceSingular: 'Programme',
      servicePlural: 'Programmes',
      staffSingular: 'Coach',
      staffPlural: 'Instructors',
      customerSingular: 'Learner',
      bookCta: 'Book a session',
      adminEyebrow: 'Academy admin',
      serviceTemplates: [
        { id: 'trial', name: 'Trial Class', durationMin: 45, basePrice: 499 },
        { id: 'coaching', name: '1:1 Coaching', durationMin: 60, basePrice: 1499 },
        { id: 'group', name: 'Group Workshop', durationMin: 90, basePrice: 799 },
      ],
      kpis: {
        today: "Today's sessions",
        pending: 'Pending enrolments',
        customers: 'Active learners',
        revenue: 'Monthly tuition',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay session fee via UPI to confirm enrolment.',
    },
    'Business Services': {
      id: 'business',
      bookingSingular: 'Booking',
      bookingPlural: 'Bookings',
      serviceSingular: 'Service',
      servicePlural: 'Services',
      staffSingular: 'Specialist',
      staffPlural: 'Team',
      customerSingular: 'Customer',
      bookCta: 'Get started',
      adminEyebrow: 'Business admin',
      serviceTemplates: [
        { id: 'consult', name: 'Discovery Consultation', durationMin: 45, basePrice: 999 },
        { id: 'project', name: 'Project Kick-off', durationMin: 90, basePrice: 2499 },
        { id: 'support', name: 'Priority Support Block', durationMin: 60, basePrice: 1499 },
      ],
      kpis: {
        today: "Today's bookings",
        pending: 'Pending approval',
        customers: 'Active customers',
        revenue: 'Monthly revenue',
      },
      nav: DEFAULT_NAV,
      paymentNote: 'Pay via UPI to confirm your booking.',
    },
  };

  function resolve(category) {
    return PACKS[category] || PACKS['Business Services'];
  }

  function navForRole(pack, role) {
    const isAdmin = ['owner', 'admin', 'staff'].includes(role);
    return pack.nav.filter((item) => !item.adminOnly || isAdmin);
  }

  function inferFromPrompt(prompt) {
    return global.ZapporaPreviewMockData?.inferCategory(prompt) || 'Business Services';
  }

  global.ZapporaPreviewDomainPacks = {
    VERSION: PACK_VERSION,
    PACKS,
    resolve,
    navForRole,
    inferFromPrompt,
  };
})(typeof window !== 'undefined' ? window : globalThis);
