import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client.js";

/**
 * Poll live status and optional location for a train number.
 * @param {string} trainNo
 * @param {boolean} [includeLocation=false]
 */
export function useLiveStatus(trainNo, includeLocation = false) {
  const statusQuery = useQuery({
    queryKey: ["train-status", trainNo],
    queryFn: () => api.getTrainStatus(trainNo, true),
    enabled: Boolean(trainNo && /^\d{5}$/.test(trainNo)),
    refetchInterval: 45_000,
    retry: 2,
  });

  const locationQuery = useQuery({
    queryKey: ["train-location", trainNo],
    queryFn: () => api.getTrainLocation(trainNo),
    enabled: Boolean(includeLocation && trainNo && /^\d{5}$/.test(trainNo)),
    refetchInterval: 45_000,
    retry: 1,
  });

  return {
    status: statusQuery.data,
    isLoading: statusQuery.isLoading,
    error: statusQuery.error,
    refetch: statusQuery.refetch,
    location: locationQuery.data,
  };
}
