// server.js
import express from 'express';
import { handler } from './build/handler.js';

const app = express();

// all requests under /lainature -> SvelteKit
app.use('/lainature', handler);

app.listen(3000, () =>
  console.log('SvelteKit running on http://localhost:3000/lainature')
);

