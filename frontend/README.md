# Frontend

Next.js App Router frontend for the Service Monitoring Dashboard.

## Run locally

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The API base URL defaults to `http://localhost:8000`; copy `.env.example` to `.env.local` to override it.

## Check a production build

```bash
npm run lint
npx tsc --noEmit
npm run build
```
