import {defineStore} from "pinia";

import {
  createCargo,
  createCustomer,
  createDriver,
  fetchCargo,
  fetchCustomers,
  fetchDrivers,
  type Cargo,
  type CargoPayload,
  type Customer,
  type CustomerPayload,
  type Driver,
  type DriverPayload,
  updateCargo,
  updateCustomer,
  updateDriver,
} from "@/api/business";

export const useBusinessStore = defineStore("business", {
  state: () => ({
    customers: [] as Customer[],
    cargo: [] as Cargo[],
    drivers: [] as Driver[],
    loadingCustomers: false,
    loadingCargo: false,
    loadingDrivers: false,
    savingCustomer: false,
    savingCargo: false,
    savingDriver: false,
  }),
  actions: {
    async loadCustomers(params: URLSearchParams) {
      this.loadingCustomers = true;
      try {
        this.customers = await fetchCustomers(params);
      } finally {
        this.loadingCustomers = false;
      }
    },
    async saveCustomer(payload: CustomerPayload, id?: number | null) {
      this.savingCustomer = true;
      try {
        const customer = id ? await updateCustomer(id, payload) : await createCustomer(payload);
        await this.loadCustomers(new URLSearchParams({limit: "200"}));
        return customer;
      } finally {
        this.savingCustomer = false;
      }
    },
    async loadCargo(params: URLSearchParams) {
      this.loadingCargo = true;
      try {
        this.cargo = await fetchCargo(params);
      } finally {
        this.loadingCargo = false;
      }
    },
    async saveCargo(payload: CargoPayload, id?: number | null) {
      this.savingCargo = true;
      try {
        const cargo = id ? await updateCargo(id, payload) : await createCargo(payload);
        return cargo;
      } finally {
        this.savingCargo = false;
      }
    },
    async loadDrivers(params: URLSearchParams) {
      this.loadingDrivers = true;
      try {
        this.drivers = await fetchDrivers(params);
      } finally {
        this.loadingDrivers = false;
      }
    },
    async saveDriver(payload: DriverPayload, id?: number | null) {
      this.savingDriver = true;
      try {
        const driver = id ? await updateDriver(id, payload) : await createDriver(payload);
        return driver;
      } finally {
        this.savingDriver = false;
      }
    },
  },
});
