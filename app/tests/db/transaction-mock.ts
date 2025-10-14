import type { NodePgDatabase } from 'drizzle-orm/node-postgres';
import type { MockInstance } from 'vitest';
import { vi } from 'vitest';

type DrizzleMethod = 'insert' | 'delete' | 'select' | 'update';

/**
 * Mock a specific Drizzle method within a transaction, allowing you to
 * control behavior on specific call counts.
 *
 * @param db - The database instance (usually the test transaction)
 * @param method - The Drizzle method to mock ('insert', 'delete', etc.)
 * @param callMap - Map of call count -> mock implementation
 * @returns Vitest spy that should be restored after the test
 *
 * @example
 * // Fail on the 2nd insert call (e.g., membership creation)
 * const spy = mockTransactionMethod(db, 'insert', {
 *   2: () => { throw new Error('Failed to insert membership'); }
 * });
 *
 * // ... test code
 *
 * spy.mockRestore();
 */
export function mockTransactionMethod(
  db: NodePgDatabase,
  method: DrizzleMethod,
  callMap: Record<number, (...args: any[]) => any>
): MockInstance {
  let callCount = 0;

  const spy = vi
    .spyOn(db, 'transaction')
    .mockImplementationOnce(async (callback: any) => {
      // Use a real nested transaction so rollback works
      return db.transaction(async (realTx) => {
        const mockTx = {
          ...realTx,
          [method]: vi.fn().mockImplementation((...args: any[]) => {
            callCount++;

            // If there's a mock for this call count, use it
            if (callMap[callCount]) {
              return callMap[callCount](...args);
            }

            // Otherwise, pass through to the real transaction method
            return (realTx[method] as any)(...args);
          }),
        };
        return callback(mockTx);
      });
    });

  return spy;
}
