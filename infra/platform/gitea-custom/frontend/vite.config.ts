import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'node:path';

// Output goes straight into Gitea's custom/public tree, served at /assets/app/*.
// Fixed file names (no hash) so templates/custom/header.tmpl can reference them;
// cache busting is the ?v= query in that template.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/assets/app/',
  resolve: { alias: { '@': path.resolve(__dirname, 'src') } },
  build: {
    outDir: path.resolve(__dirname, '../public/assets/app'),
    emptyOutDir: true,
    sourcemap: false,
    cssCodeSplit: false,
    rollupOptions: {
      input: path.resolve(__dirname, 'src/main.tsx'),
      output: {
        entryFileNames: 'luojia.js',
        chunkFileNames: '[name].js',
        assetFileNames: (info) => (info.names?.[0]?.endsWith('.css') ? 'luojia.css' : '[name][extname]'),
        manualChunks: {
          three: ['three'],
          motion: ['motion'],
        },
      },
    },
  },
});
