/**
 * Zappora Preview Domain Packs — Layer 2 vertical semantics.
 * Shared runtime UI adapts labels, nav, KPIs, and booking flows per category.
 */
(function (global) {
  'use strict';

  const PACK_VERSION = '1.1.0';

  /** @typedef {{ q: string, a: string }} FaqItem */
  /** @typedef {{ phone: string, email: string, address: string, hours: string }} ContactInfo */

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

  const MARKETING = {
    beauty: {
      faqs: [
        { q: 'How do I book an appointment?', a: 'Click Book appointment, choose your service and stylist, pick a slot, and pay via UPI to confirm.' },
        { q: 'Can I reschedule or cancel?', a: 'Yes — open your dashboard, go to Bookings, and reschedule or cancel up to 4 hours before your slot.' },
        { q: 'What payment methods do you accept?', a: 'We accept UPI (GPay, PhonePe, Paytm), cards, and cash at the salon.' },
        { q: 'Do you offer home services?', a: 'Select premium packages include at-home service in Mumbai, Delhi, and Bangalore — ask at checkout.' },
        { q: 'Is there a loyalty programme?', a: 'Members earn points on every visit. Check Plans & Billing in your account for tier benefits.' },
      ],
      contact: { phone: '+91 98765 43210', email: 'hello@{slug}.in', address: 'Bandra West, Mumbai', hours: 'Mon–Sun · 10:00 AM – 9:00 PM' },
    },
    fitness: {
      faqs: [
        { q: 'How do I book a training session?', a: 'Use Book a session to pick a class or PT slot, then confirm with UPI payment.' },
        { q: 'Can I freeze my membership?', a: 'Yes — up to 30 days per year from your member dashboard under Plans & Billing.' },
        { q: 'Are trial sessions available?', a: 'First-timers get one complimentary group class. Book via the homepage CTA.' },
        { q: 'What should I bring?', a: 'Comfortable workout gear, a water bottle, and clean indoor shoes.' },
        { q: 'Do you offer nutrition coaching?', a: 'Elite members get monthly nutrition check-ins with certified coaches.' },
      ],
      contact: { phone: '+91 99887 76655', email: 'studio@{slug}.in', address: 'Koramangala, Bangalore', hours: 'Mon–Sat · 6:00 AM – 10:00 PM' },
    },
    food: {
      faqs: [
        { q: 'How do I reserve a table?', a: 'Click Reserve a table, choose date, time, and party size, then pay the advance via UPI.' },
        { q: 'Is there a dress code?', a: 'Smart casual. We welcome families — kids menu available on request.' },
        { q: 'Can I host a private event?', a: 'Yes — private dining for 8–40 guests. Contact us or book the Private Dining experience.' },
        { q: 'Do you accommodate dietary restrictions?', a: 'Absolutely. Note allergies when booking and our chef will customise your menu.' },
        { q: 'What is your cancellation policy?', a: 'Free cancellation up to 3 hours before your reservation. Late cancels may forfeit the advance.' },
      ],
      contact: { phone: '+91 91234 56789', email: 'reservations@{slug}.in', address: 'Connaught Place, Delhi', hours: 'Daily · 12:00 PM – 11:30 PM' },
    },
    field: {
      faqs: [
        { q: 'How quickly can you dispatch a technician?', a: 'Standard visits within 24 hours. Emergency call-outs available in metro cities within 4 hours.' },
        { q: 'What areas do you cover?', a: 'We serve Mumbai, Delhi NCR, Bangalore, Pune, and Hyderabad with expanding coverage.' },
        { q: 'Is there a service warranty?', a: 'All repairs carry a 30-day workmanship warranty. Parts warranty per manufacturer.' },
        { q: 'How is pricing calculated?', a: 'Inspection fee applies on visit; repair quote shared before work begins. Pay via UPI on completion.' },
        { q: 'Can businesses get AMC plans?', a: 'Yes — annual maintenance contracts with priority dispatch. See Plans or contact sales.' },
      ],
      contact: { phone: '+91 1800 123 456', email: 'support@{slug}.in', address: 'Andheri East, Mumbai', hours: '24/7 dispatch · Office Mon–Sat 9–7' },
    },
    healthcare: {
      faqs: [
        { q: 'How do I book a consultation?', a: 'Select Book consultation, choose doctor and slot, and pay the consultation fee via UPI.' },
        { q: 'Can I get online reports?', a: 'Reports are available in your patient dashboard within 24 hours of your visit.' },
        { q: 'Do you accept health insurance?', a: 'We are empanelled with major insurers. Bring your policy card to the front desk.' },
        { q: 'What if I need to cancel?', a: 'Cancel or reschedule free up to 2 hours before your appointment from your dashboard.' },
        { q: 'Are walk-ins accepted?', a: 'Limited walk-in slots daily. Booking online guarantees your preferred time.' },
      ],
      contact: { phone: '+91 98765 11122', email: 'care@{slug}.in', address: 'Indiranagar, Bangalore', hours: 'Mon–Sat · 8:00 AM – 8:00 PM' },
    },
    retail: {
      faqs: [
        { q: 'How does store pickup work?', a: 'Place your order online, pay via UPI, and collect from our store within 2 hours.' },
        { q: 'What is your return policy?', a: 'Unworn items with tags within 7 days. Refunds processed to original payment method.' },
        { q: 'Do you ship across India?', a: 'Yes — free shipping on orders above ₹999. Delivery in 3–5 business days.' },
        { q: 'Can I book a styling session?', a: 'Book a Personal Styling Session from the services menu — includes 45 min with our stylist.' },
        { q: 'Are gift cards available?', a: 'Digital gift cards from ₹500–₹10,000. Purchase from Plans & Billing.' },
      ],
      contact: { phone: '+91 99876 54321', email: 'shop@{slug}.in', address: 'Phoenix Marketcity, Pune', hours: 'Daily · 10:00 AM – 9:30 PM' },
    },
    education: {
      faqs: [
        { q: 'How do I enrol in a programme?', a: 'Book a trial class or 1:1 coaching session, then upgrade to a full programme from your dashboard.' },
        { q: 'Are classes online or in-person?', a: 'Most programmes offer hybrid — attend in-centre or join live online sessions.' },
        { q: 'What is the batch size?', a: 'Group workshops capped at 12 learners for personalised attention.' },
        { q: 'Can I pause my subscription?', a: 'Yes — pause up to 2 weeks per quarter from Plans & Billing.' },
        { q: 'Do you offer certificates?', a: 'Completion certificates issued for all multi-week programmes.' },
      ],
      contact: { phone: '+91 91234 00099', email: 'admissions@{slug}.in', address: 'Salt Lake, Kolkata', hours: 'Mon–Sat · 9:00 AM – 7:00 PM' },
    },
    business: {
      faqs: [
        { q: 'How do I get started?', a: 'Click Get started to book a discovery call, or sign in to your dashboard to explore services.' },
        { q: 'What industries do you serve?', a: 'We work with Indian SMBs across retail, services, healthcare, and professional services.' },
        { q: 'Is there a free trial?', a: 'Yes — 14-day preview of all features. No credit card required for the trial.' },
        { q: 'How does billing work?', a: 'Monthly or annual plans in INR. Pay via UPI, card, or bank transfer.' },
        { q: 'Can I talk to someone before signing up?', a: 'Use the contact form — our team responds within one business day.' },
      ],
      contact: { phone: '+91 98765 00000', email: 'hello@{slug}.in', address: 'Cyber City, Gurugram', hours: 'Mon–Fri · 9:00 AM – 6:00 PM IST' },
    },
  };

  function slugify(name) {
    return String(name || 'business').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 16) || 'business';
  }

  function marketingFor(pack, businessName) {
    const base = MARKETING[pack.id] || MARKETING.business;
    const slug = slugify(businessName);
    const contact = {
      ...base.contact,
      email: String(base.contact.email).replace('{slug}', slug),
    };
    const name = businessName || 'Our Business';
    const faqs = base.faqs.map((item) => ({
      q: item.q.replace(/\{business\}/g, name),
      a: item.a.replace(/\{business\}/g, name),
    }));
    return { faqs, contact };
  }

  function resolve(category, businessName) {
    const pack = PACKS[category] || PACKS['Business Services'];
    return { ...pack, marketing: marketingFor(pack, businessName) };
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
