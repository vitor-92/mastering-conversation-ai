import { createContext, useContext } from "react";
import type { ErrorCategory } from "../api/types";

/** Error taxonomy, loaded once by the Layout and shared with every page. */
export const CategoriesContext = createContext<Map<string, ErrorCategory>>(new Map());

export const useCategories = () => useContext(CategoriesContext);
