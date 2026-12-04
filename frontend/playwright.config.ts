import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./e2e',timeout:180000,expect:{timeout:15000},fullyParallel:false,workers:1,retries:0,reporter:[['list'],['./e2e/terminal-reporter.ts']],outputDir:'../.test-artifacts/browser',use:{baseURL:'http://127.0.0.1:18094',headless:true,trace:'off',screenshot:'only-on-failure'},projects:[
 {name:'desktop',use:{viewport:{width:1920,height:1080}}},
 {name:'laptop',use:{viewport:{width:1366,height:768}}},
 {name:'tablet',use:{viewport:{width:768,height:1024}}},
 {name:'mobile',use:{viewport:{width:390,height:844}}},
]});
