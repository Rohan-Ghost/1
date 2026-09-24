/**
 * Zappora Production Domain Packs — role-based navigation per vertical.
 */
(function (global) {
  'use strict';

  const BEAUTY_ADMIN_NAV = [
    { id: 'dashboard', label: 'Dashboard', icon: '▦' },
    { id: 'bookings', label: 'Appointments', icon: '📋' },
    { id: 'classes', label: 'Services & Menu', icon: '💇' },
    { id: 'trainers', label: 'Stylists & Team', icon: '👥', roles: ['admin'] },
    { id: 'members', label: 'Clients', icon: '🧑', roles: ['admin'] },
    { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
    { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
    { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
  ];

  const BEAUTY_TRAINER_NAV = [
    { id: 'dashboard', label: 'My Schedule', icon: '▦' },
    { id: 'bookings', label: 'My Appointments', icon: '📋' },
    { id: 'members', label: 'My Clients', icon: '🧑' },
    { id: 'classes', label: 'Services', icon: '💇' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const BEAUTY_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Dashboard', icon: '▦' },
    { id: 'bookings', label: 'My Appointments', icon: '📅' },
    { id: 'membership', label: 'Packages', icon: '💳' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const BUSINESS_ADMIN_NAV = [
    { id: 'dashboard', label: 'Dashboard', icon: '▦' },
    { id: 'bookings', label: 'Meetings', icon: '📋' },
    { id: 'classes', label: 'Services', icon: '💼' },
    { id: 'membership', label: 'Retainers & plans', icon: '⭐', roles: ['admin'] },
    { id: 'crm', label: 'CRM pipeline', icon: '📇', roles: ['admin'] },
    { id: 'members', label: 'Clients', icon: '👥', roles: ['admin'] },
    { id: 'payments', label: 'Invoices', icon: '💳', roles: ['admin'] },
    { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
    { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
  ];

  const BUSINESS_TRAINER_NAV = [
    { id: 'dashboard', label: 'My Dashboard', icon: '▦' },
    { id: 'members', label: 'My Clients', icon: '👥' },
    { id: 'bookings', label: 'Meetings', icon: '📋' },
    { id: 'classes', label: 'Services', icon: '💼' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const BUSINESS_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Portal', icon: '▦' },
    { id: 'bookings', label: 'My Bookings', icon: '📅' },
    { id: 'classes', label: 'Services', icon: '💼' },
    { id: 'payments', label: 'Invoices', icon: '🧾' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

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

  const FOOD_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Visits', icon: '▦' },
    { id: 'classes', label: 'Menu', icon: '🍽' },
    { id: 'bookings', label: 'My Reservations', icon: '📅' },
    { id: 'orders', label: 'My Orders', icon: '🧾' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const FOOD_TRAINER_NAV = [
    { id: 'dashboard', label: 'Floor Overview', icon: '▦' },
    { id: 'bookings', label: 'Reservations', icon: '📋' },
    { id: 'classes', label: 'Menu', icon: '🍽' },
    { id: 'orders', label: 'Orders (POS)', icon: '🧾' },
    { id: 'kitchen', label: 'Kitchen (KOT)', icon: '🍳' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const RETAIL_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'Home', icon: '▦' },
    { id: 'classes', label: 'Shop', icon: '🛍' },
    { id: 'cart', label: 'Cart', icon: '🛒' },
    { id: 'orders', label: 'My Orders', icon: '📦' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const RETAIL_TRAINER_NAV = [
    { id: 'dashboard', label: 'Sales Floor', icon: '▦' },
    { id: 'classes', label: 'Catalog', icon: '🛍' },
    { id: 'bookings', label: 'Orders', icon: '📦' },
    { id: 'inventory', label: 'Inventory', icon: '📊' },
    { id: 'members', label: 'Customers', icon: '👥' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const EDUCATION_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Learning', icon: '▦' },
    { id: 'classes', label: 'Courses', icon: '📚' },
    { id: 'enrollments', label: 'My Enrollments', icon: '🎓' },
    { id: 'bookings', label: 'Class Schedule', icon: '📅' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const EDUCATION_TRAINER_NAV = [
    { id: 'dashboard', label: 'My Classes', icon: '▦' },
    { id: 'classes', label: 'Courses', icon: '📚' },
    { id: 'enrollments', label: 'Enrollments', icon: '🎓' },
    { id: 'bookings', label: 'Schedule', icon: '📅' },
    { id: 'members', label: 'Students', icon: '👥' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const FIELD_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Jobs', icon: '▦' },
    { id: 'bookings', label: 'Service History', icon: '📋' },
    { id: 'maps', label: 'Track Technician', icon: '📍' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const FIELD_TRAINER_NAV = [
    { id: 'dashboard', label: 'Today\'s Route', icon: '▦' },
    { id: 'jobs', label: 'Dispatch Board', icon: '🚐' },
    { id: 'bookings', label: 'Jobs', icon: '📋' },
    { id: 'maps', label: 'Live Map', icon: '📍' },
    { id: 'members', label: 'Customers', icon: '👥' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const REAL_ESTATE_CUSTOMER_NAV = [
    { id: 'dashboard', label: 'My Search', icon: '▦' },
    { id: 'classes', label: 'Listings', icon: '🏠' },
    { id: 'bookings', label: 'Site Visits', icon: '📅' },
    { id: 'profile', label: 'Profile', icon: '👤' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

  const REAL_ESTATE_TRAINER_NAV = [
    { id: 'dashboard', label: 'My Pipeline', icon: '▦' },
    { id: 'classes', label: 'Listings', icon: '🏠' },
    { id: 'bookings', label: 'Site Visits', icon: '📅' },
    { id: 'crm', label: 'Leads', icon: '📇' },
    { id: 'members', label: 'Buyers', icon: '👥' },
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
      staffPortalEyebrow: 'Trainer Portal',
      customerPortalEyebrow: 'Member Portal',
      kpis: {
        today: "Today's check-ins",
        pending: 'Pending renewals',
        customers: 'Active members',
        revenue: 'Monthly revenue',
      },
      customerDashboard: {
        kpi1: 'Upcoming sessions',
        kpi2: 'Membership',
        empty: 'No upcoming sessions. Book your next class!',
      },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'bookings', label: 'Sessions', icon: '📋' },
          { id: 'classes', label: 'Classes & pricing', icon: '🏋' },
          { id: 'membership', label: 'Membership plans', icon: '⭐', roles: ['admin'] },
          { id: 'trainers', label: 'Trainers', icon: '👥', roles: ['admin'] },
          { id: 'members', label: 'Members', icon: '🧑', roles: ['admin'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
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
      staffPortalEyebrow: 'Stylist Portal',
      customerPortalEyebrow: 'Client Portal',
      kpis: { today: "Today's appointments", pending: 'Pending', customers: 'Active clients', revenue: 'Monthly revenue' },
      customerDashboard: {
        kpi1: 'Upcoming appointments',
        kpi2: 'Active package',
        empty: 'No upcoming appointments. Book your next visit!',
      },
      roles: { admin: BEAUTY_ADMIN_NAV, trainer: BEAUTY_TRAINER_NAV, customer: BEAUTY_CUSTOMER_NAV },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Salon Owner' },
        trainer: { emailSuffix: 'stylist', password: 'Trainer@123', label: 'Stylist' },
        customer: { emailSuffix: 'client', password: 'Member@123', label: 'Client' },
      },
    },
    'Food & Beverage': {
      id: 'food',
      bookingSingular: 'Reservation',
      bookingPlural: 'Reservations',
      serviceSingular: 'Menu Item',
      servicePlural: 'Menu',
      staffSingular: 'Host',
      staffPlural: 'Team',
      customerSingular: 'Guest',
      bookCta: 'Reserve a table',
      bookFlow: 'reservation',
      adminEyebrow: 'Restaurant Admin',
      staffPortalEyebrow: 'Host Portal',
      customerPortalEyebrow: 'Guest Portal',
      kpis: { today: "Today's covers", pending: 'Pending orders', customers: 'Guests served', revenue: 'Daily revenue' },
      customerDashboard: { kpi1: 'Upcoming reservations', kpi2: 'Recent orders', empty: 'No upcoming reservations. Reserve a table now!' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'bookings', label: 'Reservations', icon: '📋' },
          { id: 'classes', label: 'Menu', icon: '🍽' },
          { id: 'orders', label: 'Orders (POS)', icon: '🧾', roles: ['admin'] },
          { id: 'kitchen', label: 'Kitchen (KOT)', icon: '🍳', roles: ['admin', 'trainer'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: FOOD_TRAINER_NAV,
        customer: FOOD_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Restaurant Owner' },
        trainer: { emailSuffix: 'host', password: 'Trainer@123', label: 'Host' },
        customer: { emailSuffix: 'guest', password: 'Member@123', label: 'Guest' },
      },
    },
    Retail: {
      id: 'retail',
      bookingSingular: 'Order',
      bookingPlural: 'Orders',
      serviceSingular: 'Product',
      servicePlural: 'Catalog',
      staffSingular: 'Associate',
      staffPlural: 'Team',
      customerSingular: 'Customer',
      bookCta: 'Shop now',
      bookFlow: 'shop',
      adminEyebrow: 'Store Admin',
      staffPortalEyebrow: 'Associate Portal',
      customerPortalEyebrow: 'Shopper Portal',
      kpis: { today: "Today's orders", pending: 'Pending shipments', customers: 'Customers', revenue: 'Sales' },
      customerDashboard: { kpi1: 'Open orders', kpi2: 'Cart items', empty: 'No orders yet. Browse the catalog!' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'classes', label: 'Catalog', icon: '🛍' },
          { id: 'bookings', label: 'Orders', icon: '📦' },
          { id: 'inventory', label: 'Inventory', icon: '📊', roles: ['admin'] },
          { id: 'members', label: 'Customers', icon: '👥', roles: ['admin'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'analytics', label: 'Analytics', icon: '📈', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: RETAIL_TRAINER_NAV,
        customer: RETAIL_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Store Owner' },
        trainer: { emailSuffix: 'staff', password: 'Trainer@123', label: 'Associate' },
        customer: { emailSuffix: 'shopper', password: 'Member@123', label: 'Customer' },
      },
    },
    Education: {
      id: 'education',
      bookingSingular: 'Enrollment',
      bookingPlural: 'Enrollments',
      serviceSingular: 'Course',
      servicePlural: 'Courses',
      staffSingular: 'Instructor',
      staffPlural: 'Faculty',
      customerSingular: 'Student',
      bookCta: 'Enroll now',
      bookFlow: 'appointment',
      adminEyebrow: 'Academy Admin',
      staffPortalEyebrow: 'Instructor Portal',
      customerPortalEyebrow: 'Student Portal',
      kpis: { today: "Today's classes", pending: 'Fee pending', customers: 'Active students', revenue: 'Fee collection' },
      customerDashboard: { kpi1: 'Active enrollments', kpi2: 'Fee status', empty: 'No enrollments yet. Browse courses!' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'classes', label: 'Courses', icon: '📚' },
          { id: 'enrollments', label: 'Enrollments', icon: '🎓', roles: ['admin'] },
          { id: 'bookings', label: 'Schedule', icon: '📅' },
          { id: 'members', label: 'Students', icon: '👥', roles: ['admin'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: EDUCATION_TRAINER_NAV,
        customer: EDUCATION_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Director' },
        trainer: { emailSuffix: 'coach', password: 'Trainer@123', label: 'Instructor' },
        customer: { emailSuffix: 'student', password: 'Member@123', label: 'Student' },
      },
      modules: ['enrollments', 'courses'],
    },
    'Field Services': {
      id: 'field',
      bookingSingular: 'Job',
      bookingPlural: 'Jobs',
      serviceSingular: 'Service',
      servicePlural: 'Services',
      staffSingular: 'Technician',
      staffPlural: 'Crew',
      customerSingular: 'Customer',
      bookCta: 'Book service',
      bookFlow: 'appointment',
      adminEyebrow: 'Operations Admin',
      staffPortalEyebrow: 'Technician Portal',
      customerPortalEyebrow: 'Customer Portal',
      kpis: { today: "Today's jobs", pending: 'Open tickets', customers: 'Customers', revenue: 'Job revenue' },
      customerDashboard: { kpi1: 'Open jobs', kpi2: 'Scheduled visits', empty: 'No service jobs yet. Book a visit!' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'bookings', label: 'Jobs', icon: '📋' },
          { id: 'jobs', label: 'Dispatch Board', icon: '🚐', roles: ['admin'] },
          { id: 'members', label: 'Customers', icon: '👥', roles: ['admin'] },
          { id: 'maps', label: 'Live Map', icon: '📍', roles: ['admin', 'trainer'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: FIELD_TRAINER_NAV,
        customer: FIELD_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Operations Manager' },
        trainer: { emailSuffix: 'tech', password: 'Trainer@123', label: 'Technician' },
        customer: { emailSuffix: 'customer', password: 'Member@123', label: 'Customer' },
      },
      modules: ['jobs', 'dispatch'],
    },
    Healthcare: {
      id: 'healthcare',
      blocked: true,
      blockedReason: 'Healthcare apps are not available on Zappora. Contact Enterprise sales for a future release.',
      bookingSingular: 'Appointment',
      bookingPlural: 'Appointments',
      serviceSingular: 'Consultation',
      servicePlural: 'Services',
      staffSingular: 'Doctor',
      staffPlural: 'Clinical Team',
      customerSingular: 'Patient',
      bookCta: 'Book consultation',
      adminEyebrow: 'Clinic Admin',
      kpis: { today: "Today's appointments", pending: 'Lab pending', customers: 'Active patients', revenue: 'Collections' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'bookings', label: 'Appointments', icon: '📋' },
          { id: 'consent', label: 'Patient Consent', icon: '📄', roles: ['admin'] },
          { id: 'members', label: 'Patients', icon: '🧑', roles: ['admin'] },
          { id: 'payments', label: 'Billing', icon: '💳', roles: ['admin'] },
          { id: 'analytics', label: 'Analytics', icon: '📊', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: [
          { id: 'dashboard', label: 'My Schedule', icon: '▦' },
          { id: 'bookings', label: 'My Appointments', icon: '📋' },
          { id: 'members', label: 'My Patients', icon: '🧑' },
          { id: 'profile', label: 'Profile', icon: '👤' },
        ],
        customer: BEAUTY_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Clinic Admin' },
        trainer: { emailSuffix: 'doctor', password: 'Trainer@123', label: 'Doctor' },
        customer: { emailSuffix: 'patient', password: 'Member@123', label: 'Patient' },
      },
      modules: ['consent', 'healthcare'],
      complianceZone: 'B',
    },
    'Real Estate': {
      id: 'real_estate',
      bookingSingular: 'Site Visit',
      bookingPlural: 'Site Visits',
      serviceSingular: 'Listing',
      servicePlural: 'Listings',
      staffSingular: 'Agent',
      staffPlural: 'Sales Team',
      customerSingular: 'Buyer',
      bookCta: 'Schedule visit',
      bookFlow: 'appointment',
      adminEyebrow: 'Brokerage Admin',
      staffPortalEyebrow: 'Agent Portal',
      customerPortalEyebrow: 'Buyer Portal',
      kpis: { today: "Today's visits", pending: 'Open leads', customers: 'Active buyers', revenue: 'Deal pipeline' },
      customerDashboard: { kpi1: 'Scheduled visits', kpi2: 'Saved listings', empty: 'No site visits yet. Browse listings!' },
      roles: {
        admin: [
          { id: 'dashboard', label: 'Dashboard', icon: '▦' },
          { id: 'classes', label: 'Listings', icon: '🏠' },
          { id: 'bookings', label: 'Site Visits', icon: '📅' },
          { id: 'crm', label: 'Leads (CRM)', icon: '📇', roles: ['admin'] },
          { id: 'members', label: 'Buyers', icon: '👥', roles: ['admin'] },
          { id: 'payments', label: 'Payments', icon: '💳', roles: ['admin'] },
          { id: 'settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
        ],
        trainer: REAL_ESTATE_TRAINER_NAV,
        customer: REAL_ESTATE_CUSTOMER_NAV,
      },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Broker Owner' },
        trainer: { emailSuffix: 'agent', password: 'Trainer@123', label: 'Agent' },
        customer: { emailSuffix: 'buyer', password: 'Member@123', label: 'Buyer' },
      },
      modules: ['crm', 'listings'],
    },
    'Business Services': {
      id: 'business',
      bookingSingular: 'Booking',
      bookingPlural: 'Bookings',
      serviceSingular: 'Service',
      servicePlural: 'Services',
      staffSingular: 'Consultant',
      staffPlural: 'Team',
      customerSingular: 'Client',
      bookCta: 'Book consultation',
      adminEyebrow: 'Business Admin',
      staffPortalEyebrow: 'Consultant Portal',
      customerPortalEyebrow: 'Client Portal',
      kpis: { today: "Today's meetings", pending: 'Open deals', customers: 'Clients', revenue: 'Revenue' },
      customerDashboard: {
        kpi1: 'Upcoming meetings',
        kpi2: 'Active retainer',
        empty: 'No meetings scheduled. Book a consultation!',
      },
      roles: { admin: BUSINESS_ADMIN_NAV, trainer: BUSINESS_TRAINER_NAV, customer: BUSINESS_CUSTOMER_NAV },
      defaultCredentials: {
        admin: { emailSuffix: 'admin', password: 'Admin@123', label: 'Owner' },
        trainer: { emailSuffix: 'consultant', password: 'Trainer@123', label: 'Consultant' },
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
    medical: 'Healthcare',
    retail: 'Retail',
    education: 'Education',
    field: 'Field Services',
    business: 'Business Services',
    'real estate': 'Real Estate',
    realestate: 'Real Estate',
    property: 'Real Estate',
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

  const FEED_NAV = { id: 'feed', label: 'Feed', icon: '📡' };

  function navForRole(pack, role) {
    const raw = String(role || 'customer').toLowerCase();
    const normalized = raw === 'owner'
      ? 'admin'
      : raw === 'staff' || raw === 'employee' || raw === 'associate' || raw === 'host'
        ? 'trainer'
        : raw === 'guest' || raw === 'shopper' || raw === 'member' || raw === 'client' || raw === 'student' || raw === 'buyer'
          ? 'customer'
          : raw === 'coach' || raw === 'tech' || raw === 'agent'
            ? 'trainer'
            : raw;
    const nav = pack.roles?.[normalized] || pack.roles?.customer || CUSTOMER_NAV;
    const filtered = nav.filter((item) => !item.roles || item.roles.includes(normalized));
    if (filtered.some((item) => item.id === 'feed')) return filtered;
    return [FEED_NAV, ...filtered];
  }

  global.ZapporaProductionDomainPacks = { resolve, navForRole, PACKS };
})(typeof window !== 'undefined' ? window : globalThis);
