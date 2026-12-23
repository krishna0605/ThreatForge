import type { Config } from 'jest';
import nextJest from 'next/jest';

const createJestConfig = nextJest({ dir: './' });

const config: Config = {
  testEnvironment: 'jsdom',
  setupFilesAfterEnv: ['<rootDir>/jest.setup.tsx'],
  moduleNameMapper: {
    '^@/(.*)$': '<rootDir>/src/$1',
  },
  testPathIgnorePatterns: ['<rootDir>/node_modules/', '<rootDir>/.next/', '<rootDir>/e2e/', '<rootDir>/__tests__/samples.ts', '<rootDir>/__tests__/show.tsx'],
  modulePathIgnorePatterns: ['<rootDir>/.next/'],
  // This script is copied into the page as text, so nothing may be added to it.
  coveragePathIgnorePatterns: ['/node_modules/', '<rootDir>/src/lib/early.ts'],
  coverageThreshold: {
    global: {
      branches: 40,
      functions: 30,
      lines: 45,
      statements: 45,
    },
  },
};

export default createJestConfig(config);
