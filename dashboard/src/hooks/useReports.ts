import { useQuery } from '@tanstack/react-query'
import {
  fetchBreakdown,
  fetchCameras,
  fetchGenderAgeMatrix,
  fetchSummary,
  fetchTimeseries,
  fetchVisits,
} from '../lib/api'
import type { Filters } from '../lib/types'

function filterKey(filters: Filters) {
  return [
    filters.date_from,
    filters.date_to,
    filters.camera_id ?? '',
    filters.gender.join(','),
    filters.age_range.join(','),
    filters.include_unknown,
    filters.min_dwell,
  ]
}

export function useSummary(filters: Filters) {
  return useQuery({
    queryKey: ['summary', ...filterKey(filters)],
    queryFn: () => fetchSummary(filters),
  })
}

export function useTimeseries(filters: Filters, granularity: 'hour' | 'day') {
  return useQuery({
    queryKey: ['timeseries', granularity, ...filterKey(filters)],
    queryFn: () => fetchTimeseries(filters, granularity),
  })
}

export function useBreakdown(filters: Filters, by: 'gender' | 'age_range' | 'camera') {
  return useQuery({
    queryKey: ['breakdown', by, ...filterKey(filters)],
    queryFn: () => fetchBreakdown(filters, by),
  })
}

export function useGenderAgeMatrix(filters: Filters) {
  return useQuery({
    queryKey: ['gender-age-matrix', ...filterKey(filters)],
    queryFn: () => fetchGenderAgeMatrix(filters),
  })
}

export function useVisits(
  filters: Filters,
  page: { limit: number; offset: number; orderBy?: string; orderDir?: 'asc' | 'desc' },
) {
  return useQuery({
    queryKey: ['visits', ...filterKey(filters), page.limit, page.offset, page.orderBy, page.orderDir],
    queryFn: () => fetchVisits(filters, page),
  })
}

export function useCameras() {
  return useQuery({
    queryKey: ['cameras'],
    queryFn: fetchCameras,
    staleTime: 60_000,
  })
}
