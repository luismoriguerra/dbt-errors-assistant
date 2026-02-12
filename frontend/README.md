# DBT Debug Agent - Frontend

Next.js frontend for the DBT Debug Agent application.

## Setup

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Configure Environment

The frontend expects the backend to be running at `http://localhost:7777`. You can change this by editing `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:7777
```

### 3. Start the Development Server

```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`.

## Features

- **File Upload**: Drag-and-drop upload for dbt log files
- **Run List**: View all previously uploaded runs
- **Report Page**: Detailed analysis with:
  - Run metadata cards
  - Error breakdown charts (by type, layer, domain)
  - Filterable error table with expandable details

## Tech Stack

- Next.js 15 (App Router)
- React 19
- TypeScript
- Tailwind CSS
- Radix UI components
- Recharts for visualizations
- Framer Motion for animations
