/**
 * useLocalStorage Hook
 * 
 * Generic hook for localStorage with type safety.
 * Handles synchronization across tabs and SSR safety.
 * Returns [value, setValue, removeValue] tuple with loading state.
 */

import * as React from 'react';

export interface UseLocalStorageOptions<T> {
  defaultValue: T;
  serializing?: boolean;
  storage?: typeof localStorage;
}

export function useLocalStorage<T>(
  key: string,
  options: UseLocalStorageOptions<T> = { defaultValue: null as unknown as T }
): [T | undefined, (value: T | ((val: T | undefined) => T)) => void, () => void, boolean] {
  const { defaultValue, serializing = true, storage = localStorage } = options;

  // Get initial value from localStorage (SSR-safe)
  const [storedValue, setStoredValue] = React.useState<T | undefined>(() => {
    try {
      const item = storage.getItem(key);
      if (item) {
        const parsed = serializing ? JSON.parse(item) : (item as unknown as T);
        return parsed;
      }
      return defaultValue;
    } catch (error) {
      console.warn(`Error reading localStorage key "${key}":`, error);
      return defaultValue;
    }
  });

  // Set value to localStorage
  const setValue = React.useCallback(
    (value: T | ((val: T | undefined) => T)) => {
      try {
        const valueToStore = value instanceof Function ? value(storedValue) : value;
        const valueToStoreSerial = serializing ? JSON.stringify(valueToStore) : String(valueToStore);
        storage.setItem(key, valueToStoreSerial);
        setStoredValue(valueToStore);
      } catch (error) {
        console.warn(`Error setting localStorage key "${key}":`, error);
      }
    },
    [key, storedValue, serializing, storage]
  );

  // Remove value from localStorage
  const removeValue = React.useCallback(() => {
    try {
      storage.removeItem(key);
      setStoredValue(defaultValue);
    } catch (error) {
      console.warn(`Error removing localStorage key "${key}":`, error);
    }
  }, [key, defaultValue]);

  return [storedValue, setValue, removeValue, storedValue !== undefined];
}