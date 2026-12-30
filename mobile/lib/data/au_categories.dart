/// The built-in Australian small-business chart of accounts.
///
/// This is the category library the receipt classifier, the setup wizard and
/// the category picker all draw from. It is deliberately plain data: no
/// Flutter, no I/O, no `dart:io`, so it runs on the web and in unit tests.
///
/// GST treatment follows the ATO's small-business rules:
/// * `Non-Capital Expense` — ordinary taxable purchase, GST credit at 1B.
/// * `Capital Expense` — capital purchase, GST credit at 1B but reported
///   at G10.
/// * `GST-Free Expense` — no GST was charged, so no 1B credit.
/// * `Input-Taxed Expense` — the supplier did not charge GST (bank and
///   financial fees are the classic example), so no 1B credit.
///
/// Income uses `Income with GST`, `GST-Free Income` or `Export Income`.
/// Input-taxed financial income (bank interest) is recorded as
/// `GST-Free Income` because that is the only no-GST income type the `.qbs`
/// schema and BAS calculator understand.
library;

import '../receipts/models.dart';

// ---------------------------------------------------------------------------
// Income
// ---------------------------------------------------------------------------

const List<PresetCategory> _incomePresets = [
  PresetCategory(
    name: 'Sales',
    type: CategoryTypes.income,
    note: 'Sales of goods or services with GST — report at G1 and 1A',
  ),
  PresetCategory(
    name: 'Retail Sales',
    type: CategoryTypes.income,
    note: 'Over-the-counter sales: taxable, GST on the tax invoice',
  ),
  PresetCategory(
    name: 'Wholesale Sales',
    type: CategoryTypes.income,
    note: 'B2B sales: GST applies when you are registered',
  ),
  PresetCategory(
    name: 'Online Sales',
    type: CategoryTypes.income,
    note: 'Marketplace and e-commerce sales: GST applies to AU customers',
  ),
  PresetCategory(
    name: 'Cafe & Bar Sales',
    type: CategoryTypes.income,
    note: 'Food and drink for consumption on premises: taxable',
  ),
  PresetCategory(
    name: 'Restaurant Sales',
    type: CategoryTypes.income,
    note: 'Dine-in and takeaway: taxable unless the food is GST-free',
  ),
  PresetCategory(
    name: 'Service Income',
    type: CategoryTypes.income,
    note: 'Services: GST applies where the supply is taxable',
  ),
  PresetCategory(
    name: 'Consulting Income',
    type: CategoryTypes.income,
    note: 'Consulting fees: taxable supply, GST on each invoice',
  ),
  PresetCategory(
    name: 'Labour Income',
    type: CategoryTypes.income,
    note: 'Labour hire: taxable supply; PAYG withholding may apply',
  ),
  PresetCategory(
    name: 'Contract Income',
    type: CategoryTypes.income,
    note: 'Progress claims: GST on each taxable supply',
  ),
  PresetCategory(
    name: 'Commission Income',
    type: CategoryTypes.income,
    note: 'Commission: taxable supply, GST on the commission',
  ),
  PresetCategory(
    name: 'Rent Received',
    type: CategoryTypes.income,
    note: 'Commercial rent: taxable; residential rent is input-taxed',
  ),
  PresetCategory(
    name: 'Hire Income',
    type: CategoryTypes.income,
    note: 'Equipment hire: taxable supply',
  ),
  PresetCategory(
    name: 'Freight & Delivery Income',
    type: CategoryTypes.income,
    note: 'Freight charged to customers: taxable',
  ),
  PresetCategory(
    name: 'Catering Income',
    type: CategoryTypes.income,
    note: 'Catering: taxable even when the food itself is GST-free',
  ),
  PresetCategory(
    name: 'Tuition & Course Fees',
    type: CategoryTypes.income,
    note: 'Most education is GST-free — check your course type',
  ),
  PresetCategory(
    name: 'Membership Income',
    type: CategoryTypes.income,
    note: 'Club and association subscriptions: usually taxable',
  ),
  PresetCategory(
    name: 'Ticket Sales',
    type: CategoryTypes.income,
    note: 'Event tickets: taxable supply',
  ),
  PresetCategory(
    name: 'Product Sales',
    type: CategoryTypes.income,
    note: 'Goods sold: taxable unless the item is GST-free',
  ),
  PresetCategory(
    name: 'Repair Income',
    type: CategoryTypes.income,
    note: 'Repairs and servicing: taxable supply',
  ),
  PresetCategory(
    name: 'Installation Income',
    type: CategoryTypes.income,
    note: 'Installation work: taxable supply',
  ),
  PresetCategory(
    name: 'Management Fees',
    type: CategoryTypes.income,
    note: 'Management and administration fees: taxable supply',
  ),
  PresetCategory(
    name: 'Fresh Food Sales',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Basic food: GST-free, report at G3',
  ),
  PresetCategory(
    name: 'Export Sales',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.export,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Exports: GST-free, report at G2',
  ),
  PresetCategory(
    name: 'Donations Received',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Genuine gifts: GST-free, no 1A',
  ),
  PresetCategory(
    name: 'Government Grants',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Grants: generally outside GST — confirm the grant terms',
  ),
  PresetCategory(
    name: 'Government Subsidies',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Subsidies: not consideration for a supply',
  ),
  PresetCategory(
    name: 'Insurance Payouts',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Insurance settlement: not a taxable sale',
  ),
  PresetCategory(
    name: 'Interest Income',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Input-taxed financial supply: no GST',
  ),
  PresetCategory(
    name: 'Asset Sale Proceeds',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Sale of business assets: GST only if taxable and registered',
  ),
  PresetCategory(
    name: 'Foreign Exchange Gains',
    type: CategoryTypes.income,
    incomeType: IncomeTypes.gstFree,
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'FX gain: outside the GST system',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — cost of goods sold
// ---------------------------------------------------------------------------

const List<PresetCategory> _cogs = [
  PresetCategory(
    name: 'Stock Purchases',
    cogs: true,
    note: 'Goods bought to resell — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Raw Materials',
    cogs: true,
    note: 'Materials consumed in production — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Ingredients & Produce',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    cogs: true,
    note: 'Fresh food is GST-free: no 1B credit',
  ),
  PresetCategory(
    name: 'Packaging & Consumables',
    cogs: true,
    note: 'Packaging used to deliver the sale — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Bottles & Containers',
    cogs: true,
    note:
        'Deposit containers: claim GST only on the container, not the deposit',
  ),
  PresetCategory(
    name: 'Merchandise for Resale',
    cogs: true,
    note: 'Branded stock for resale — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Trade Supplies',
    cogs: true,
    note: 'Parts and sundries consumed on the job — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Freight Inward',
    cogs: true,
    note: 'Freight-in is part of cost of goods — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Imported Goods',
    cogs: true,
    note: 'GST on imports is paid at the border — claim it at 1B',
  ),
  PresetCategory(
    name: 'Customs Duty & Clearance',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    cogs: true,
    note: 'Customs duty and clearance fees carry no GST',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — motor vehicle
// ---------------------------------------------------------------------------

const List<PresetCategory> _motorVehicle = [
  PresetCategory(
    name: 'Fuel',
    note: 'Deduct business-use share — logbook or cents-per-km method',
  ),
  PresetCategory(
    name: 'Vehicle Servicing & Repairs',
    note: 'Business-use share only; keep the logbook',
  ),
  PresetCategory(
    name: 'Tyres',
    note: 'Business-use share; replacement tyres are not capital',
  ),
  PresetCategory(
    name: 'Vehicle Registration & CTP',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Registration and CTP are GST-free government charges',
  ),
  PresetCategory(
    name: 'Vehicle Insurance',
    note: 'GST applies to the premium; stamp duty is not claimable',
  ),
  PresetCategory(
    name: 'Vehicle Lease',
    note: 'Claim the business-use share of lease payments',
  ),
  PresetCategory(
    name: 'Vehicle Loan Interest',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Interest is input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Tolls & Parking',
    note: 'Business-use share of tolls and parking',
  ),
  PresetCategory(
    name: 'Vehicle Running Costs',
    note: 'Car washes and small running costs — logbook required',
  ),
  PresetCategory(
    name: 'Novated Lease',
    note: 'Novated lease: salary-sacrificed, claim the business-use share',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — travel
// ---------------------------------------------------------------------------

const List<PresetCategory> _travel = [
  PresetCategory(
    name: 'Domestic Air Travel',
    note: 'Business travel within Australia — GST applies',
  ),
  PresetCategory(
    name: 'International Air Travel',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'International passenger transport is GST-free',
  ),
  PresetCategory(
    name: 'Accommodation',
    note: 'Business travel accommodation — GST applies',
  ),
  PresetCategory(
    name: 'Meals While Travelling',
    note: 'Overnight travel meals are deductible; keep the itinerary',
  ),
  PresetCategory(
    name: 'Taxi & Rideshare',
    note: 'Business travel: keep the trip receipt',
  ),
  PresetCategory(
    name: 'Train Bus & Ferry',
    note: 'Public transport for business travel — GST applies',
  ),
  PresetCategory(
    name: 'Car Hire',
    note: 'Hire car for business travel — GST applies',
  ),
  PresetCategory(
    name: 'Visas & Passports',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Government passport and visa fees are GST-free',
  ),
  PresetCategory(
    name: 'Travel Insurance',
    note: 'Travel insurance premium: GST applies',
  ),
  PresetCategory(
    name: 'Travel Allowances',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Allowance paid to staff: no GST; report at W1',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — home office
// ---------------------------------------------------------------------------

const List<PresetCategory> _homeOffice = [
  PresetCategory(
    name: 'Home Office Electricity',
    businessUse: 20,
    note: 'Only the home-office share; fixed-rate or actual method',
  ),
  PresetCategory(
    name: 'Home Office Gas',
    businessUse: 20,
    note: 'Only the home-office share of the gas bill',
  ),
  PresetCategory(
    name: 'Home Office Internet',
    businessUse: 20,
    note: 'Business-use share of the internet plan',
  ),
  PresetCategory(
    name: 'Home Office Phone & Mobile',
    businessUse: 20,
    note: 'Itemise business calls or use a reasonable estimate',
  ),
  PresetCategory(
    name: 'Home Office Rent',
    businessUse: 20,
    note: 'Rateable home-office portion; no GST credit on residential rent',
  ),
  PresetCategory(
    name: 'Home Office Occupancy',
    businessUse: 20,
    note: 'Rateable portion of rates, insurance and repairs',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — commercial premises
// ---------------------------------------------------------------------------

const List<PresetCategory> _occupancy = [
  PresetCategory(
    name: 'Rent',
    note: 'Commercial rent: GST applies when the landlord is registered',
  ),
  PresetCategory(
    name: 'Strata & Body Corporate',
    note: 'Strata levies for business premises — GST applies',
  ),
  PresetCategory(
    name: 'Council Rates',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Council rates are GST-free: no 1B credit',
  ),
  PresetCategory(
    name: 'Water & Sewerage',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Water and sewerage charges are GST-free',
  ),
  PresetCategory(
    name: 'Land Tax',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Land tax is GST-free',
  ),
  PresetCategory(
    name: 'Commercial Insurance',
    note: 'Building and contents premium: GST applies',
  ),
  PresetCategory(
    name: 'Cleaning',
    note: 'Cleaning of business premises — GST applies',
  ),
  PresetCategory(
    name: 'Security Services',
    note: 'Security monitoring and patrols — GST applies',
  ),
  PresetCategory(
    name: 'Repairs & Maintenance',
    note:
        'Repairs to business premises — GST applies; improvements are capital',
  ),
  PresetCategory(
    name: 'Premises Electricity',
    note: 'Business premises electricity — GST applies',
  ),
  PresetCategory(
    name: 'Premises Gas',
    note: 'Business premises gas — GST applies',
  ),
  PresetCategory(
    name: 'Waste & Recycling',
    note: 'Waste removal and recycling — GST applies',
  ),
  PresetCategory(
    name: 'Storage & Warehousing',
    note: 'Storage of stock and equipment — GST applies',
  ),
  PresetCategory(
    name: 'Property Management Fees',
    note: 'Agent fees on business premises — GST applies',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — office and technology
// ---------------------------------------------------------------------------

const List<PresetCategory> _office = [
  PresetCategory(
    name: 'Stationery',
    note: 'Paper, toner and desk supplies — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Office Supplies',
    note: 'General office consumables — GST credit at 1B',
  ),
  PresetCategory(
    name: 'Printing & Copying',
    note: 'Print and copy charges — GST applies',
  ),
  PresetCategory(
    name: 'Postage',
    note: 'Postage is GST-free when supplied by Australia Post',
  ),
  PresetCategory(
    name: 'Courier',
    note: 'Courier and freight-out services — GST applies',
  ),
  PresetCategory(
    name: 'Computer Equipment',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note:
        'Capital if over the instant asset write-off threshold (currently '
        r'$20k; was $1,000) — otherwise non-capital',
  ),
  PresetCategory(
    name: 'Software Subscriptions',
    note: 'SaaS subscriptions — GST applies; capitalise long-term licences',
  ),
  PresetCategory(
    name: 'IT Support',
    note: 'Managed IT and helpdesk — GST applies',
  ),
  PresetCategory(
    name: 'Computer Repairs',
    note: 'Repairs to computers and peripherals — GST applies',
  ),
  PresetCategory(
    name: 'Data & Hosting',
    note: 'Cloud hosting and data services — GST applies',
  ),
  PresetCategory(
    name: 'Domain Names',
    note: 'Domain registration and renewal — GST applies',
  ),
  PresetCategory(
    name: 'Telephone & Internet',
    note: 'Business phone and internet — claim the business-use share',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — marketing
// ---------------------------------------------------------------------------

const List<PresetCategory> _marketing = [
  PresetCategory(
    name: 'Advertising',
    note: 'Advertising is generally deductible — GST applies',
  ),
  PresetCategory(
    name: 'Social Media Advertising',
    note: 'Paid social ads — GST applies; keep the platform invoice',
  ),
  PresetCategory(name: 'Graphic Design', note: 'Design services — GST applies'),
  PresetCategory(
    name: 'Website Costs',
    note: 'Website build and hosting — GST applies; capitalise major builds',
  ),
  PresetCategory(
    name: 'Marketing Events & Sponsorship',
    note: 'Sponsorship and events — GST applies; keep the agreement',
  ),
  PresetCategory(name: 'Signage', note: 'Business signage — GST applies'),
  PresetCategory(
    name: 'Promotional Items',
    note: 'Branded giveaways — GST applies; gifts may be entertainment',
  ),
  PresetCategory(
    name: 'Photography & Video',
    note: 'Product and brand photography — GST applies',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — professional services
// ---------------------------------------------------------------------------

const List<PresetCategory> _professional = [
  PresetCategory(
    name: 'Accounting & BAS Agent Fees',
    note: 'BAS agent fees are deductible — GST applies',
  ),
  PresetCategory(
    name: 'Bookkeeping',
    note: 'Bookkeeping services — GST applies',
  ),
  PresetCategory(
    name: 'Legal Fees',
    note:
        'Business legal costs — GST applies; capital costs may be added to '
        'the asset cost base',
  ),
  PresetCategory(
    name: 'Business Consulting',
    note: 'Consulting advice — GST applies',
  ),
  PresetCategory(
    name: 'Business Coaching',
    note: 'Coaching and mentoring — GST applies',
  ),
  PresetCategory(
    name: 'Tax Agent Fees',
    note: 'Tax agent fees are deductible — GST applies',
  ),
  PresetCategory(
    name: 'Audit Fees',
    note: 'Audit and assurance fees — GST applies',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — financial
// ---------------------------------------------------------------------------

const List<PresetCategory> _financial = [
  PresetCategory(
    name: 'Bank Fees & Charges',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Bank fees are input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Merchant & Payment Fees',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Merchant fees are input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Payment Gateway Fees',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'PayPal/Stripe fees are input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Interest Expense',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Interest is input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Loan Application Fees',
    note: 'Loan establishment fees — GST applies where charged',
  ),
  PresetCategory(
    name: 'Foreign Exchange Fees',
    note: 'FX conversion fees — GST applies to the fee',
  ),
  PresetCategory(
    name: 'Credit Card Fees',
    includesGst: false,
    expenseType: ExpenseTypes.inputTaxed,
    note: 'Card annual fees are input-taxed: no GST credit',
  ),
  PresetCategory(
    name: 'Bad Debts',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Bad debt write-off: claim a GST adjustment, not a 1B credit',
  ),
  PresetCategory(
    name: 'Bank Guarantee Fees',
    note: 'Bank guarantee fees — GST applies where charged',
  ),
  PresetCategory(
    name: 'ATO Interest & Penalties',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'ATO interest and penalties are GST-free',
  ),
  PresetCategory(
    name: 'Fines & Penalties',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Fines are not deductible — record so the BAS is complete',
  ),
  PresetCategory(
    name: 'GST Adjustments',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Adjustment for bad debts, credits or changed use',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — people
// ---------------------------------------------------------------------------

const List<PresetCategory> _people = [
  PresetCategory(
    name: 'Wages & Salaries',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Wages carry no GST; report at W1 on the BAS',
  ),
  PresetCategory(
    name: 'Superannuation',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Super contributions carry no GST',
  ),
  PresetCategory(
    name: 'Contractor & Subcontractor Fees',
    note: 'GST applies when the contractor is registered; withhold if no ABN',
  ),
  PresetCategory(
    name: 'PAYG Withholding',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'PAYG withheld is not an expense; report at W2',
  ),
  PresetCategory(
    name: 'Workers Compensation Insurance',
    note: 'Workers comp premium — GST applies where charged',
  ),
  PresetCategory(
    name: 'Staff Training',
    note: 'Work-related training — GST applies',
  ),
  PresetCategory(
    name: 'Recruitment Fees',
    note: 'Recruitment and placement fees — GST applies',
  ),
  PresetCategory(
    name: 'Uniforms',
    note: 'Compulsory uniforms — GST applies; claim the business-use share',
  ),
  PresetCategory(
    name: 'Staff Amenities',
    note: 'Tea, coffee and staffroom supplies — GST applies',
  ),
  PresetCategory(
    name: 'Gifts & Entertainment',
    note: 'Entertainment may be only 50% deductible; GST credit follows',
  ),
  PresetCategory(
    name: 'Protective Clothing & PPE',
    note: 'PPE and protective clothing — GST applies',
  ),
  PresetCategory(
    name: 'Laundry & Dry Cleaning',
    note: 'Laundering protective clothing — GST applies',
  ),
  PresetCategory(
    name: 'Union & Association Fees',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Union dues are GST-free membership',
  ),
  PresetCategory(
    name: 'Employee Bonuses',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Bonuses are wages: no GST; report at W1',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — capital assets
// ---------------------------------------------------------------------------

const List<PresetCategory> _assets = [
  PresetCategory(
    name: 'Computer Hardware',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note:
        'Capital: instant asset write-off threshold applies (currently '
        r'$20k; was $1,000)',
  ),
  PresetCategory(
    name: 'Office Furniture',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: desks and chairs; small items may be written off',
  ),
  PresetCategory(
    name: 'Plant & Equipment',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: GST credit at 1B, reported at G10',
  ),
  PresetCategory(
    name: 'Vehicle Purchase',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'GST credit capped at the luxury car tax limit',
  ),
  PresetCategory(
    name: 'Leasehold Improvements',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: fit-out costs; depreciate over the lease term',
  ),
  PresetCategory(
    name: 'Capitalised Software',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: major software builds; claim GST at 1B',
  ),
  PresetCategory(
    name: 'Depreciation',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Non-cash depreciation — do not claim GST again',
  ),
  PresetCategory(
    name: 'Second-Hand Assets',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'GST credit only if the seller was registered and charged GST',
  ),
  PresetCategory(
    name: 'Tools & Equipment',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: tools over the instant asset write-off threshold',
  ),
  PresetCategory(
    name: 'Workshop Machinery',
    capital: true,
    expenseType: ExpenseTypes.capital,
    note: 'Capital: machinery and fixed plant — GST at 1B',
  ),
];

// ---------------------------------------------------------------------------
// Expenses — other business costs
// ---------------------------------------------------------------------------

const List<PresetCategory> _other = [
  PresetCategory(
    name: 'Donations',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Gifts to deductible gift recipients: GST-free deduction',
  ),
  PresetCategory(
    name: 'Memberships & Subscriptions',
    note: 'Industry body and association fees — GST applies where charged',
  ),
  PresetCategory(
    name: 'Licences & Permits',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Government licences and permits are GST-free',
  ),
  PresetCategory(
    name: 'Government Fees & Charges',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'Government fees are GST-free',
  ),
  PresetCategory(
    name: 'Business Insurance',
    note: 'Business insurance premium — GST applies; stamp duty does not',
  ),
  PresetCategory(
    name: 'Research & Development',
    note: 'R&D costs — GST applies; consider the R&D tax incentive',
  ),
  PresetCategory(
    name: 'Samples',
    note: 'Product samples given away — GST applies; no sale recorded',
  ),
  PresetCategory(
    name: 'Freight Outward',
    note: 'Delivery to customers — GST applies',
  ),
  PresetCategory(
    name: 'Foreign Exchange Losses',
    includesGst: false,
    expenseType: ExpenseTypes.gstFree,
    note: 'FX loss: outside the GST system',
  ),
  PresetCategory(
    name: 'E-commerce Platform Fees',
    note: 'Shopify and marketplace fees — GST applies where charged',
  ),
  PresetCategory(
    name: 'Safety Equipment',
    note: 'First aid, extinguishers and safety gear — GST applies',
  ),
  PresetCategory(
    name: 'Tools & Consumables',
    note: 'Small tools and consumables below the asset threshold',
  ),
  PresetCategory(
    name: 'Equipment Hire',
    note: 'Short-term equipment hire — GST applies',
  ),
  PresetCategory(
    name: 'Professional Indemnity Insurance',
    note: 'Professional indemnity premium — GST applies',
  ),
  PresetCategory(
    name: 'Books & Technical Literature',
    note: 'Technical books and manuals — GST applies',
  ),
  PresetCategory(
    name: 'Conferences & Seminars',
    note: 'Conferences and seminars — GST applies; keep the program',
  ),
  PresetCategory(
    name: 'Self-Education',
    note: 'Work-related study — GST applies where charged',
  ),
  PresetCategory(
    name: 'Subscriptions & Publications',
    note: 'Trade magazines and publications — GST applies',
  ),
  PresetCategory(
    name: 'Factory & Workshop Costs',
    note: 'Workshop running costs — GST applies',
  ),
  PresetCategory(
    name: 'Sundry Expenses',
    note: 'Small business expenses under \$10 each (no GST credit needed)',
  ),
];

// ---------------------------------------------------------------------------
// Public taxonomy
// ---------------------------------------------------------------------------

/// Every built-in category: income first, then expenses.
const List<PresetCategory> auPresetCategories = [
  ..._incomePresets,
  ..._cogs,
  ..._motorVehicle,
  ..._travel,
  ..._homeOffice,
  ..._occupancy,
  ..._office,
  ..._marketing,
  ..._professional,
  ..._financial,
  ..._people,
  ..._assets,
  ..._other,
];

final Map<String, PresetCategory> _presetByLower = {
  for (final preset in auPresetCategories) preset.name.toLowerCase(): preset,
};

/// Categories of [type] (`CategoryTypes.income`, `.expense` or `.employee`).
List<PresetCategory> presetsFor(String type) {
  final wanted = type.trim().toLowerCase();
  return [
    for (final preset in auPresetCategories)
      if (preset.type.toLowerCase() == wanted) preset,
  ];
}

/// Case-insensitive lookup by display name.
PresetCategory? presetByName(String name) =>
    _presetByLower[name.trim().toLowerCase()];

// ---------------------------------------------------------------------------
// Merchant knowledge base
// ---------------------------------------------------------------------------

/// Australian merchant names mapped to a preset category.
///
/// Keys are UPPERCASE fragments that appear in receipt text. Longest match
/// wins, so `BUNNINGS WAREHOUSE` beats `BUNNINGS` and `UBER EATS` beats `UBER`.
/// Every value must be a name in [auPresetCategories].
const Map<String, String> auMerchantCategories = {
  // Groceries, food wholesalers and liquor
  'WOOLWORTHS': 'Stock Purchases',
  'WOOLWORTHS METRO': 'Stock Purchases',
  'WOOLWORTHS ONLINE': 'Stock Purchases',
  'COLES': 'Stock Purchases',
  'COLES EXPRESS': 'Stock Purchases',
  'COLES ONLINE': 'Stock Purchases',
  'IGA': 'Stock Purchases',
  'ALDI': 'Stock Purchases',
  'FOODLAND': 'Stock Purchases',
  'COSTCO': 'Stock Purchases',
  'METCASH': 'Stock Purchases',
  'CAMPBELLS': 'Stock Purchases',
  'BIDFOOD': 'Stock Purchases',
  'PFD FOOD SERVICES': 'Stock Purchases',
  'COUNTRY GROCERS': 'Stock Purchases',
  'CHEFS WAREHOUSE': 'Stock Purchases',
  'HARRIS FARM': 'Ingredients & Produce',
  'FISHO': 'Ingredients & Produce',
  'BAKERS DELIGHT': 'Ingredients & Produce',
  'BAKERS MAISON': 'Ingredients & Produce',
  'DAN MURPHY': 'Stock Purchases',
  'BWS': 'Stock Purchases',
  'LIQUORLAND': 'Stock Purchases',

  // Fuel
  'AMPOL': 'Fuel',
  'AMPOL FOODWORKS': 'Fuel',
  'CALTEX': 'Fuel',
  'BP': 'Fuel',
  'SHELL': 'Fuel',
  'UNITED PETROLEUM': 'Fuel',
  '7-ELEVEN': 'Fuel',
  'EG FUEL': 'Fuel',
  'METRO FUEL': 'Fuel',
  'MOBIL': 'Fuel',
  'OTR': 'Fuel',

  // Hardware, tools and trade suppliers
  'BUNNINGS': 'Tools & Consumables',
  'BUNNINGS WAREHOUSE': 'Tools & Consumables',
  'BUNNINGS TRADE': 'Tools & Consumables',
  'MITRE 10': 'Tools & Consumables',
  'TOTAL TOOLS': 'Tools & Consumables',
  'SYDNEY TOOLS': 'Tools & Consumables',
  'BLACKWOODS': 'Tools & Consumables',
  'HARE & FORBES': 'Tools & Consumables',
  'MOTION AUSTRALIA': 'Tools & Consumables',
  'BEARING WHOLESALERS': 'Tools & Consumables',
  'REECE': 'Trade Supplies',
  'TRADELINK': 'Trade Supplies',
  'PLUMBERS SUPPLIES': 'Trade Supplies',
  'ACTROL': 'Trade Supplies',
  "MIDDY'S": 'Trade Supplies',
  'CNW': 'Trade Supplies',
  'AUSSIE DISPOSALS': 'Safety Equipment',
  'ANACONDA': 'Safety Equipment',
  'BCF': 'Safety Equipment',
  'MACPAC': 'Safety Equipment',
  'KATHMANDU': 'Safety Equipment',
  'SAFETYQUIP': 'Safety Equipment',
  'RSEA': 'Safety Equipment',

  // Office, print and furniture
  'OFFICEWORKS': 'Office Supplies',
  'STAPLES': 'Office Supplies',
  'WINC': 'Office Supplies',
  'COMPLETE OFFICE SUPPLIES': 'Office Supplies',
  'OFFICE NATIONAL': 'Office Supplies',
  'OFFICE CHOICE': 'Office Supplies',
  'COS': 'Office Supplies',
  'IKEA': 'Office Furniture',
  'FANTASTIC FURNITURE': 'Office Furniture',
  'TEMPLE & WEBSTER': 'Office Furniture',
  'ERGONOMICS': 'Office Furniture',
  'OFFICE FURNITURE': 'Office Furniture',
  'SNAP PRINT': 'Printing & Copying',
  'KWIK KOPY': 'Printing & Copying',
  'VISTAPRINT': 'Printing & Copying',
  'INSTANT COLOUR PRESS': 'Printing & Copying',
  'SIGNWAVE': 'Signage',

  // Electronics and software
  'JB HI-FI': 'Computer Hardware',
  'HARVEY NORMAN': 'Computer Hardware',
  'THE GOOD GUYS': 'Computer Hardware',
  'APPLE': 'Computer Hardware',
  'MICROSOFT 365': 'Software Subscriptions',
  'MICROSOFT AZURE': 'Data & Hosting',
  'MICROSOFT': 'Software Subscriptions',
  'AMAZON WEB SERVICES': 'Data & Hosting',
  'AMAZON AU': 'Office Supplies',
  'AMAZON': 'Office Supplies',
  'EBAY': 'Office Supplies',
  'KMART': 'Office Supplies',
  'TARGET': 'Office Supplies',
  'BIG W': 'Office Supplies',
  'MYER': 'Office Supplies',
  'DAVID JONES': 'Office Supplies',
  'SPOTLIGHT': 'Raw Materials',
  'XERO': 'Software Subscriptions',
  'MYOB': 'Software Subscriptions',
  'QUICKBOOKS': 'Software Subscriptions',
  'RECKON': 'Software Subscriptions',
  'DROPBOX': 'Software Subscriptions',
  'GOOGLE CLOUD': 'Data & Hosting',
  'GOOGLE ADS': 'Social Media Advertising',
  'GOOGLE': 'Software Subscriptions',
  'ADOBE': 'Software Subscriptions',
  'CANVA': 'Software Subscriptions',
  'SLACK': 'Software Subscriptions',
  'ZOOM': 'Software Subscriptions',
  'ATLASSIAN': 'Software Subscriptions',
  'GITHUB': 'Software Subscriptions',
  'FIGMA': 'Software Subscriptions',
  'SHOPIFY': 'E-commerce Platform Fees',
  'STRIPE': 'Payment Gateway Fees',
  'SQUARE': 'Payment Gateway Fees',
  'PAYPAL': 'Payment Gateway Fees',
  'TYRO': 'Merchant & Payment Fees',
  'AFTERPAY': 'Merchant & Payment Fees',
  'ZIPPAY': 'Merchant & Payment Fees',
  'ZIP PAY': 'Merchant & Payment Fees',
  'ZIP': 'Merchant & Payment Fees',
  'SENDLE': 'Courier',
  'AUSTRALIA POST': 'Postage',
  'AUSPOST': 'Postage',
  'STARTRACK': 'Courier',
  'TNT': 'Courier',
  'DHL': 'Courier',
  'FEDEX': 'Courier',
  'ARAMEX': 'Courier',
  'NETFLIX': 'Staff Amenities',
  'SPOTIFY': 'Staff Amenities',
  'AWS': 'Data & Hosting',
  'CLOUDFLARE': 'Data & Hosting',
  'GODADDY': 'Domain Names',
  'CRAZY DOMAINS': 'Domain Names',
  'VENTRAIP': 'Domain Names',
  'WIX': 'Website Costs',
  'SQUARESPACE': 'Website Costs',
  'MAILCHIMP': 'Advertising',
  'HUBSPOT': 'Software Subscriptions',

  // Rideshare, travel and accommodation
  'UBER EATS': 'Gifts & Entertainment',
  'UBER': 'Taxi & Rideshare',
  'DIDI': 'Taxi & Rideshare',
  'OLA': 'Taxi & Rideshare',
  'MENULOG': 'Gifts & Entertainment',
  'DOORDASH': 'Gifts & Entertainment',
  'DELIVEROO': 'Gifts & Entertainment',
  'AIRTASKER': 'Contractor & Subcontractor Fees',
  'AIRBNB': 'Accommodation',
  'QANTAS': 'Domestic Air Travel',
  'VIRGIN AUSTRALIA': 'Domestic Air Travel',
  'JETSTAR': 'Domestic Air Travel',
  'REX': 'Domestic Air Travel',
  'WEBJET': 'Domestic Air Travel',
  'FLIGHT CENTRE': 'Domestic Air Travel',
  'HERTZ': 'Car Hire',
  'AVIS': 'Car Hire',
  'BUDGET': 'Car Hire',
  'EUROPCAR': 'Car Hire',
  'THRIFTY': 'Car Hire',
  'QUEST': 'Accommodation',
  'MANTRA': 'Accommodation',
  'MERITON': 'Accommodation',
  'OAKS': 'Accommodation',
  'TRAVELODGE': 'Accommodation',
  'IBIS': 'Accommodation',
  'NOVOTEL': 'Accommodation',
  'CROWN': 'Accommodation',
  'RYDGES': 'Accommodation',
  'ACCOR': 'Accommodation',
  'VELOCITY': 'Domestic Air Travel',

  // Automotive
  'SUPERCHEAP AUTO': 'Vehicle Servicing & Repairs',
  'REPCO': 'Vehicle Servicing & Repairs',
  'AUTOBARN': 'Vehicle Servicing & Repairs',
  'BEAUREPAIRES': 'Tyres',
  'BOB JANE': 'Tyres',
  'TYREPOWER': 'Tyres',
  'KMART TYRE': 'Tyres',
  'MYCAR': 'Vehicle Servicing & Repairs',
  'ULTRATUNE': 'Vehicle Servicing & Repairs',

  // Telecommunications
  'TELSTRA': 'Telephone & Internet',
  'OPTUS': 'Telephone & Internet',
  'VODAFONE': 'Telephone & Internet',
  'TPG': 'Telephone & Internet',
  'AUSSIE BROADBAND': 'Telephone & Internet',
  'IINET': 'Telephone & Internet',
  'BELONG': 'Telephone & Internet',
  'AMAYSIM': 'Telephone & Internet',
  'SPINTEL': 'Telephone & Internet',
  'DODO': 'Telephone & Internet',

  // Pharmacy, health funds and safety
  'CHEMIST WAREHOUSE': 'Safety Equipment',
  'PRICELINE': 'Safety Equipment',
  'AMCAL': 'Safety Equipment',
  'TERRY WHITE': 'Safety Equipment',
  'SPECSAVERS': 'Safety Equipment',
  'BUPA': 'Staff Amenities',
  'MEDIBANK': 'Staff Amenities',
  'HCF': 'Staff Amenities',
  'NIB': 'Staff Amenities',

  // Banks, government and utilities
  'NAB': 'Bank Fees & Charges',
  'COMMONWEALTH BANK': 'Bank Fees & Charges',
  'ANZ': 'Bank Fees & Charges',
  'WESTPAC': 'Bank Fees & Charges',
  'ST GEORGE': 'Bank Fees & Charges',
  'BANKWEST': 'Bank Fees & Charges',
  'BENDIGO': 'Bank Fees & Charges',
  'ING': 'Bank Fees & Charges',
  'MACQUARIE': 'Bank Fees & Charges',
  'SUNCORP': 'Bank Fees & Charges',
  'ATO': 'ATO Interest & Penalties',
  'SERVICE NSW': 'Government Fees & Charges',
  'VCAT': 'Legal Fees',
  'WORKSAFE': 'Workers Compensation Insurance',
  'ASIC': 'Government Fees & Charges',
  'FAIR WORK': 'Government Fees & Charges',
  'SEEK': 'Recruitment Fees',
  'INDEED': 'Recruitment Fees',
  'LINKEDIN': 'Recruitment Fees',
  'ADT': 'Security Services',
  'CHUBB': 'Security Services',
  'JJ RICHARDS': 'Waste & Recycling',
  'CLEANAWAY': 'Waste & Recycling',
  'VEOLIA': 'Waste & Recycling',
  'AGL': 'Premises Electricity',
  'ORIGIN ENERGY': 'Premises Electricity',
  'ENERGY AUSTRALIA': 'Premises Electricity',
  'SYDNEY WATER': 'Water & Sewerage',
  'SA WATER': 'Water & Sewerage',
  'YARRA VALLEY WATER': 'Water & Sewerage',
  'UNITYWATER': 'Water & Sewerage',
  'AAMI': 'Business Insurance',
  'NRMA': 'Business Insurance',
  'RACV': 'Business Insurance',
  'ALLIANZ': 'Business Insurance',
  'QBE': 'Business Insurance',
  'CGU': 'Business Insurance',
  'GIO': 'Business Insurance',
  'BUDGET DIRECT': 'Vehicle Insurance',
  'RAY WHITE': 'Rent',
  'LJ HOOKER': 'Rent',

  // Cafes and fast food (defaults to staff amenities)
  'GUZMAN Y GOMEZ': 'Staff Amenities',
  'GRILL D': 'Staff Amenities',
  'NANDO S': 'Staff Amenities',
  'DOMINO S': 'Staff Amenities',
  'PIZZA HUT': 'Staff Amenities',
  'KFC': 'Staff Amenities',
  'MCDONALD S': 'Staff Amenities',
  'HUNGRY JACK S': 'Staff Amenities',
  'RED ROOSTER': 'Staff Amenities',
  'SUBWAY': 'Staff Amenities',
  'STARBUCKS': 'Staff Amenities',
  'GLORIA JEAN S': 'Staff Amenities',
  'ZARRAFFA S': 'Staff Amenities',
  'ZARRAFA S': 'Staff Amenities',
  'BOOST JUICE': 'Staff Amenities',
};

// ---------------------------------------------------------------------------
// Receipt keyword knowledge base
// ---------------------------------------------------------------------------

/// Generic UPPERCASE words and phrases found on receipts, mapped to a preset
/// category. Keys are matched on word boundaries after normalisation.
const Map<String, String> auCategoryKeywords = {
  // Motor vehicle
  'FUEL': 'Fuel',
  'DIESEL': 'Fuel',
  'UNLEADED': 'Fuel',
  'PETROL': 'Fuel',
  'LPG': 'Fuel',
  'ADBLUE': 'Fuel',
  'REGISTRATION': 'Vehicle Registration & CTP',
  'REGO': 'Vehicle Registration & CTP',
  'CTP': 'Vehicle Registration & CTP',
  'TOLL': 'Tolls & Parking',
  'TOLLS': 'Tolls & Parking',
  'PARKING': 'Tolls & Parking',
  'METER': 'Tolls & Parking',
  'CAR WASH': 'Vehicle Running Costs',
  'SERVICING': 'Vehicle Servicing & Repairs',
  'MECHANIC': 'Vehicle Servicing & Repairs',
  'TYRE': 'Tyres',
  'TYRES': 'Tyres',
  'WHEEL ALIGNMENT': 'Tyres',
  'CAR INSURANCE': 'Vehicle Insurance',
  'VEHICLE LEASE': 'Vehicle Lease',
  'FINANCE LEASE': 'Vehicle Lease',
  'LOGBOOK': 'Vehicle Running Costs',
  'LOG BOOK': 'Vehicle Running Costs',
  'ODOMETER': 'Vehicle Running Costs',
  'KM TRAVEL': 'Vehicle Running Costs',
  'NOVATED': 'Novated Lease',
  'CHATTEL MORTGAGE': 'Vehicle Loan Interest',

  // Travel
  'HOTEL': 'Accommodation',
  'MOTEL': 'Accommodation',
  'RESORT': 'Accommodation',
  'FLIGHT': 'Domestic Air Travel',
  'AIRFARE': 'Domestic Air Travel',
  'AIR TICKET': 'Domestic Air Travel',
  'BOARDING PASS': 'Domestic Air Travel',
  'ACCOMMODATION': 'Accommodation',
  'TRAVEL': 'Domestic Air Travel',
  'TAXI': 'Taxi & Rideshare',
  'UBER': 'Taxi & Rideshare',
  'RIDESHARE': 'Taxi & Rideshare',
  'TRAIN': 'Train Bus & Ferry',
  'BUS': 'Train Bus & Ferry',
  'FERRY': 'Train Bus & Ferry',
  'OPAL': 'Train Bus & Ferry',
  'MYKI': 'Train Bus & Ferry',
  'VISA': 'Visas & Passports',
  'PASSPORT': 'Visas & Passports',
  'TRAVEL INSURANCE': 'Travel Insurance',
  'TRAVEL ALLOWANCE': 'Travel Allowances',

  // Office and technology
  'STATIONERY': 'Stationery',
  'PAPER': 'Stationery',
  'TONER': 'Stationery',
  'INK': 'Stationery',
  'PRINTER': 'Computer Equipment',
  'LAPTOP': 'Computer Hardware',
  'MONITOR': 'Computer Hardware',
  'DESKTOP': 'Computer Hardware',
  'KEYBOARD': 'Computer Hardware',
  'SERVER': 'Computer Hardware',
  'COMPUTER': 'Computer Equipment',
  'HARD DRIVE': 'Computer Hardware',
  'HARDWARE': 'Computer Hardware',
  'SOFTWARE': 'Software Subscriptions',
  'APPS': 'Software Subscriptions',
  'MOBILE': 'Telephone & Internet',
  'PHONE': 'Telephone & Internet',
  'INTERNET': 'Telephone & Internet',
  'BROADBAND': 'Telephone & Internet',
  'NBN': 'Telephone & Internet',
  'DATA PLAN': 'Telephone & Internet',
  'AIRTIME': 'Telephone & Internet',
  'WIFI': 'IT Support',
  'NETWORK': 'IT Support',
  'CABLING': 'IT Support',
  'IT SUPPORT': 'IT Support',
  'DATA RECOVERY': 'IT Support',
  'COMPUTER REPAIR': 'Computer Repairs',
  'PHONE REPAIR': 'Computer Repairs',
  'SCREEN REPLACEMENT': 'Computer Repairs',
  'HOSTING': 'Data & Hosting',
  'HOSTING FEE': 'Data & Hosting',
  'CLOUD': 'Data & Hosting',
  'AWS': 'Data & Hosting',
  'SERVER HOSTING': 'Data & Hosting',
  'EMAIL HOSTING': 'Data & Hosting',
  'DOMAIN': 'Domain Names',
  'DOMAIN RENEWAL': 'Domain Names',
  'SSL': 'Domain Names',
  'WEBSITE': 'Website Costs',

  // Utilities and premises
  'ELECTRICITY': 'Premises Electricity',
  'ELECTRICITY BILL': 'Premises Electricity',
  'POWER BILL': 'Premises Electricity',
  'ENERGY': 'Premises Electricity',
  'GAS': 'Premises Gas',
  'WATER': 'Water & Sewerage',
  'WATER BILL': 'Water & Sewerage',
  'SEWERAGE': 'Water & Sewerage',
  'RATES': 'Council Rates',
  'COUNCIL RATES': 'Council Rates',
  'COUNCIL': 'Council Rates',
  'RATES NOTICE': 'Council Rates',
  'LAND TAX': 'Land Tax',
  'RENT': 'Rent',
  'STRATA': 'Strata & Body Corporate',
  'BODY CORPORATE': 'Strata & Body Corporate',
  'HOME OFFICE': 'Home Office Occupancy',
  'CLEANING': 'Cleaning',
  'CLEANING SUPPLIES': 'Cleaning',
  'SECURITY': 'Security Services',
  'SECURITY MONITORING': 'Security Services',
  'ALARM': 'Security Services',
  'CCTV': 'Security Services',
  'REPAIRS': 'Repairs & Maintenance',
  'MAINTENANCE': 'Repairs & Maintenance',
  'ELECTRICIAN': 'Repairs & Maintenance',
  'PLUMBER': 'Repairs & Maintenance',
  'PEST CONTROL': 'Repairs & Maintenance',
  'AIR CONDITIONING': 'Repairs & Maintenance',
  'WASTE': 'Waste & Recycling',
  'RECYCLING': 'Waste & Recycling',
  'TIP FEES': 'Waste & Recycling',
  'SKIP BIN': 'Waste & Recycling',
  'SKIP HIRE': 'Waste & Recycling',
  'WASTE REMOVAL': 'Waste & Recycling',
  'STORAGE': 'Storage & Warehousing',
  'STORAGE FEE': 'Storage & Warehousing',
  'SELF STORAGE': 'Storage & Warehousing',
  'WAREHOUSE': 'Storage & Warehousing',

  // Insurance
  'INSURANCE': 'Business Insurance',
  'INSURANCE PREMIUM': 'Business Insurance',
  'PUBLIC LIABILITY': 'Business Insurance',
  'PROFESSIONAL INDEMNITY': 'Professional Indemnity Insurance',
  'WORKERS COMP': 'Workers Compensation Insurance',

  // Marketing and print
  'ADVERTISING': 'Advertising',
  'FACEBOOK ADS': 'Social Media Advertising',
  'GOOGLE ADS': 'Social Media Advertising',
  'INSTAGRAM ADS': 'Social Media Advertising',
  'LINKEDIN ADS': 'Social Media Advertising',
  'PRINTING': 'Printing & Copying',
  'FLYER': 'Printing & Copying',
  'SIGNAGE': 'Signage',
  'SIGN': 'Signage',
  'SIGN WRITING': 'Signage',
  'BANNER': 'Signage',
  'POSTAGE': 'Postage',
  'COURIER': 'Courier',
  'FREIGHT': 'Freight Outward',
  'FREIGHT IN': 'Freight Inward',
  'FREIGHT OUT': 'Freight Outward',
  'GRAPHIC DESIGN': 'Graphic Design',
  'LOGO': 'Graphic Design',
  'PHOTOGRAPHY': 'Photography & Video',
  'VIDEO': 'Photography & Video',
  'DRONE': 'Photography & Video',
  'PROMO': 'Promotional Items',
  'PROMOTIONAL': 'Promotional Items',
  'SPONSORSHIP': 'Marketing Events & Sponsorship',
  'SPONSOR': 'Marketing Events & Sponsorship',
  'EVENT': 'Marketing Events & Sponsorship',
  'EXHIBITION': 'Marketing Events & Sponsorship',
  'FUNDRAISING': 'Marketing Events & Sponsorship',

  // Professional services
  'ACCOUNTING': 'Accounting & BAS Agent Fees',
  'BAS AGENT': 'Accounting & BAS Agent Fees',
  'BOOKKEEPING': 'Bookkeeping',
  'LEGAL': 'Legal Fees',
  'SOLICITOR': 'Legal Fees',
  'COURT FEE': 'Legal Fees',
  'WITNESS': 'Legal Fees',
  'CONSULTING': 'Business Consulting',
  'CONSULTANT': 'Business Consulting',
  'COACHING': 'Business Coaching',
  'RESEARCH': 'Research & Development',
  'R AND D': 'Research & Development',
  'RESEARCH AND DEVELOPMENT': 'Research & Development',

  // Financial
  'BANK FEE': 'Bank Fees & Charges',
  'BANK CHARGES': 'Bank Fees & Charges',
  'LATE FEE': 'Bank Fees & Charges',
  'OVERDRAFT': 'Bank Fees & Charges',
  'ATM FEE': 'Bank Fees & Charges',
  'MONTHLY FEE': 'Bank Fees & Charges',
  'MERCHANT FEE': 'Merchant & Payment Fees',
  'CARD FEE': 'Merchant & Payment Fees',
  'TRANSACTION FEE': 'Merchant & Payment Fees',
  'STRIPE FEE': 'Payment Gateway Fees',
  'PAYPAL FEE': 'Payment Gateway Fees',
  'SQUARE FEE': 'Payment Gateway Fees',
  'INTEREST': 'Interest Expense',
  'LOAN': 'Loan Application Fees',
  'FINANCE': 'Loan Application Fees',
  'BANK GUARANTEE': 'Bank Guarantee Fees',
  'CREDIT CARD FEE': 'Credit Card Fees',
  'BAD DEBT': 'Bad Debts',
  'ATO INTEREST': 'ATO Interest & Penalties',
  'GST ADJUSTMENT': 'GST Adjustments',
  'FINE': 'Fines & Penalties',
  'PENALTY': 'Fines & Penalties',
  'FX': 'Foreign Exchange Fees',
  'FOREX': 'Foreign Exchange Fees',
  'E-COMMERCE': 'E-commerce Platform Fees',
  'MARKETPLACE FEE': 'E-commerce Platform Fees',
  'PLATFORM FEE': 'E-commerce Platform Fees',
  'EBAY FEE': 'E-commerce Platform Fees',
  'AMAZON FEE': 'E-commerce Platform Fees',
  'SHOPIFY FEE': 'E-commerce Platform Fees',

  // People
  'SUPER': 'Superannuation',
  'SUPERANNUATION': 'Superannuation',
  'WAGES': 'Wages & Salaries',
  'SALARY': 'Wages & Salaries',
  'PAYROLL': 'Wages & Salaries',
  'PAYG': 'PAYG Withholding',
  'WITHHOLDING': 'PAYG Withholding',
  'SUB CONTRACTOR': 'Contractor & Subcontractor Fees',
  'SUBCONTRACTOR': 'Contractor & Subcontractor Fees',
  'CONTRACTOR': 'Contractor & Subcontractor Fees',
  'TRAINING': 'Staff Training',
  'COURSE': 'Staff Training',
  'CONFERENCE': 'Conferences & Seminars',
  'SEMINAR': 'Conferences & Seminars',
  'WORKSHOP': 'Factory & Workshop Costs',
  'FACTORY': 'Factory & Workshop Costs',
  'WORKSHOP COSTS': 'Factory & Workshop Costs',
  'UNIFORM': 'Uniforms',
  'WORKWEAR': 'Uniforms',
  'PPE': 'Protective Clothing & PPE',
  'BOOTS': 'Protective Clothing & PPE',
  'GLOVES': 'Protective Clothing & PPE',
  'HELMET': 'Protective Clothing & PPE',
  'VEST': 'Protective Clothing & PPE',
  'HARD HAT': 'Protective Clothing & PPE',
  'SAFETY': 'Safety Equipment',
  'CHEMIST': 'Safety Equipment',
  'FIRST AID': 'Safety Equipment',
  'FIRE EXTINGUISHER': 'Safety Equipment',
  'SMOKE ALARM': 'Safety Equipment',
  'EAR PLUGS': 'Safety Equipment',
  'DUST MASK': 'Safety Equipment',
  'SUNSCREEN': 'Safety Equipment',
  'LAUNDRY': 'Laundry & Dry Cleaning',
  'UNION': 'Union & Association Fees',
  'UNION FEE': 'Union & Association Fees',
  'ASSOCIATION FEE': 'Union & Association Fees',
  'RECRUITMENT': 'Recruitment Fees',

  // Stock, tools and consumables
  'TOOLS': 'Tools & Consumables',
  'EQUIPMENT': 'Plant & Equipment',
  'MACHINERY': 'Plant & Equipment',
  'FURNITURE': 'Office Furniture',
  'DESK': 'Office Furniture',
  'CHAIR': 'Office Furniture',
  'CAMERA': 'Photography & Video',
  'HIRE': 'Equipment Hire',
  'RENTAL': 'Equipment Hire',
  'HIRE EQUIPMENT': 'Equipment Hire',
  'PLANT HIRE': 'Equipment Hire',
  'SCAFFOLD': 'Equipment Hire',
  'CRANE HIRE': 'Equipment Hire',
  'STOCK': 'Stock Purchases',
  'GROCERIES': 'Stock Purchases',
  'MERCHANDISE': 'Stock Purchases',
  'RAW MATERIALS': 'Raw Materials',
  'PACKAGING': 'Packaging & Consumables',
  'CARTON': 'Packaging & Consumables',
  'LABEL': 'Packaging & Consumables',
  'CONSUMABLES': 'Packaging & Consumables',
  'DISPOSABLE': 'Packaging & Consumables',
  'NAPKIN': 'Packaging & Consumables',
  'STRAW': 'Packaging & Consumables',
  'BOTTLE': 'Bottles & Containers',
  'IMPORT': 'Imported Goods',
  'CUSTOMS': 'Customs Duty & Clearance',
  'DUTY': 'Customs Duty & Clearance',
  'DEPRECIATION': 'Depreciation',
  'SAMPLE': 'Samples',

  // Food and staff amenities
  'COFFEE': 'Staff Amenities',
  'COFFEE BEANS': 'Raw Materials',
  'FOOD': 'Staff Amenities',
  'MEALS': 'Meals While Travelling',
  'MEAL': 'Meals While Travelling',
  'LUNCH': 'Meals While Travelling',
  'DINNER': 'Gifts & Entertainment',
  'ENTERTAINMENT': 'Gifts & Entertainment',
  'CLIENT': 'Gifts & Entertainment',
  'CLIENT GIFT': 'Gifts & Entertainment',
  'GIFT': 'Gifts & Entertainment',
  'GIFT CARD': 'Gifts & Entertainment',
  'HAMPERS': 'Gifts & Entertainment',
  'CHRISTMAS': 'Gifts & Entertainment',
  'CHRISTMAS PARTY': 'Gifts & Entertainment',
  'STAFF': 'Staff Amenities',
  'STAFF AMENITIES': 'Staff Amenities',
  'KITCHEN SUPPLIES': 'Staff Amenities',
  'FLU VACCINE': 'Staff Amenities',
  'MILK': 'Ingredients & Produce',
  'BREAD': 'Ingredients & Produce',
  'VEGETABLES': 'Ingredients & Produce',
  'FRUIT': 'Ingredients & Produce',
  'MEAT': 'Ingredients & Produce',
  'SEAFOOD': 'Ingredients & Produce',
  'FLOUR': 'Raw Materials',
  'SUGAR': 'Raw Materials',
  'BAKING': 'Raw Materials',
  'BEANS': 'Raw Materials',
  'COCOA': 'Raw Materials',
  'SYRUP': 'Raw Materials',

  // Memberships, learning and other
  'MEMBERSHIP': 'Memberships & Subscriptions',
  'SUBSCRIPTION': 'Software Subscriptions',
  'SUBSCRIPTION FEE': 'Memberships & Subscriptions',
  'LICENCE': 'Licences & Permits',
  'LICENSE': 'Licences & Permits',
  'PERMIT': 'Licences & Permits',
  'PATENT': 'Licences & Permits',
  'TRADEMARK': 'Licences & Permits',
  'COUNCIL FEE': 'Government Fees & Charges',
  'GOVERNMENT FEE': 'Government Fees & Charges',
  'ASIC FEE': 'Government Fees & Charges',
  'BUSINESS NAME': 'Government Fees & Charges',
  'PASSPORT FEE': 'Visas & Passports',
  'DONATION': 'Donations',
  'DONATIONS': 'Donations',
  'CHARITY': 'Donations',
  'BOOKS': 'Books & Technical Literature',
  'TECHNICAL BOOK': 'Books & Technical Literature',
  'BOOKSHOP': 'Books & Technical Literature',
  'TEXTBOOK': 'Books & Technical Literature',
  'PUBLICATION': 'Subscriptions & Publications',
  'MAGAZINE': 'Subscriptions & Publications',
  'NEWSPAPER': 'Subscriptions & Publications',
  'MAGAZINE SUB': 'Subscriptions & Publications',
  'ONLINE COURSE': 'Self-Education',
  'TUITION': 'Self-Education',
  'STUDY': 'Self-Education',
  'TAFE': 'Self-Education',
  'UNIVERSITY': 'Self-Education',
  'LEASE': 'Vehicle Lease',
};

/// Optional starter employee names for a brand-new worksheet.
const List<String> auDefaultEmployeeNames = [];
