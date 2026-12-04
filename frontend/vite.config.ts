import { defineConfig } from 'vitest/config';
import { loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig(({mode})=>{const {APP_PORT='8001'}=loadEnv(mode,'..','APP_PORT');return {plugins:[react()],server:{port:5173,proxy:{'/api':`http://localhost:${APP_PORT}`}},test:{maxWorkers:4,exclude:['e2e/**','node_modules/**'],environment:'jsdom',setupFiles:['./src/test-setup.ts']}};});
