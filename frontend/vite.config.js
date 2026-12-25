import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // Generous limits: on an 8 GB laptop the first lazy-loaded page can take several seconds in tests.
  test: { testTimeout: 60000, hookTimeout: 60000 },
});
