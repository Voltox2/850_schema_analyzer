#!/usr/bin/env python3
"""
EDI 850 Purchase Order Segment Analyzer

This script analyzes EDI 850 Purchase Order documents to count segments,
extract key information, and provide insights for prompt optimization.

Usage: python edi_850_analyzer.py <directory_path>
"""

import os
import sys
import json
import re
from collections import defaultdict, Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Any

@dataclass
class SegmentInfo:
    """Information about an EDI segment"""
    tag: str
    elements: List[str]
    raw_content: str
    line_number: int

@dataclass
class EDI850Analysis:
    """Complete analysis of an EDI 850 document"""
    filename: str
    segment_counts: Dict[str, int]
    segments: List[SegmentInfo]
    total_segments: int
    header_segments: List[str]
    line_item_segments: List[str]
    total_line_items: int
    key_data_points: Dict[str, Any]

class EDI850Analyzer:
    """Analyzer for EDI 850 Purchase Order documents"""

    def __init__(self, schema_file: str):
        self.schema_file = schema_file
        self.segment_definitions = self._load_segment_definitions_from_schema()
        self.segment_schemas = self._extract_segment_schemas()

    def _load_segment_definitions_from_schema(self) -> Dict[str, str]:
        """Load segment definitions from the schema file"""
        try:
            with open(self.schema_file, 'r', encoding='utf-8') as f:
                schema = json.load(f)
            
            segment_definitions = {}
            schemas = schema.get('components', {}).get('schemas', {})
            
            for key, value in schemas.items():
                if isinstance(value, dict) and 'x-openedi-segment-id' in value:
                    segment_id = value['x-openedi-segment-id']
                    # Generate description from properties if available
                    description = self._generate_segment_description(segment_id, value)
                    segment_definitions[segment_id] = description
            
            return segment_definitions
            
        except Exception as e:
            print(f"Warning: Could not load schema file {self.schema_file}: {e}")
            return {}

    def _extract_segment_schemas(self) -> Dict[str, Dict]:
        """Extract detailed segment schemas from the schema file"""
        try:
            with open(self.schema_file, 'r', encoding='utf-8') as f:
                schema = json.load(f)
            
            segment_schemas = {}
            schemas = schema.get('components', {}).get('schemas', {})
            
            for key, value in schemas.items():
                if isinstance(value, dict) and 'x-openedi-segment-id' in value:
                    segment_id = value['x-openedi-segment-id']
                    segment_schemas[segment_id] = value
            
            return segment_schemas
            
        except Exception as e:
            print(f"Warning: Could not extract segment schemas: {e}")
            return {}

    def _generate_segment_description(self, segment_id: str, schema: Dict) -> str:
        """Generate a description for a segment based on its schema"""
        # Try to infer description from common patterns
        if segment_id == 'ST':
            return 'Transaction Set Header'
        elif segment_id == 'BEG':
            return 'Beginning Segment for Purchase Order'
        elif segment_id == 'PO1':
            return 'Baseline Item Data'
        elif segment_id == 'N1':
            return 'Party Identification'
        elif segment_id == 'DTM':
            return 'Date/Time Reference'
        elif segment_id == 'AMT':
            return 'Monetary Amount Information'
        elif segment_id == 'CTT':
            return 'Transaction Totals'
        elif segment_id == 'SE':
            return 'Transaction Set Trailer'
        else:
            # Extract from required fields or properties
            properties = schema.get('properties', {})
            if properties:
                # Use the first property name as a hint
                first_prop = list(properties.keys())[0] if properties else segment_id
                return f'Segment {segment_id} - {first_prop.replace("_", " ").title()}'
            return f'EDI Segment {segment_id}'

    def parse_edi_file(self, filepath: str) -> EDI850Analysis:
        """Parse an EDI 850 file and return analysis"""
        try:
            with open(filepath, 'r', encoding='utf-8') as file:
                content = file.read()
        except UnicodeDecodeError:
            with open(filepath, 'r', encoding='latin-1') as file:
                content = file.read()
        
        # Split into segments (~ is segment terminator)
        raw_segments = [seg.strip() for seg in content.split('~') if seg.strip()]
        
        segments = []
        segment_counts = Counter()
        line_number = 1
        
        for raw_segment in raw_segments:
            if '*' in raw_segment:
                elements = raw_segment.split('*')
                tag = elements[0]
                
                segment_info = SegmentInfo(
                    tag=tag,
                    elements=elements,
                    raw_content=raw_segment,
                    line_number=line_number
                )
                
                segments.append(segment_info)
                segment_counts[tag] += 1
                line_number += 1

        # Categorize segments based on schema or common patterns
        header_segments = [s.tag for s in segments if s.tag in self.segment_definitions]
        line_item_segments = [s.tag for s in segments if s.tag == 'PO1' or 'line' in self.segment_definitions.get(s.tag, '').lower()]
        
        # Count line items (PO1 segments)
        total_line_items = segment_counts.get('PO1', 0)
        
        # Extract key data points
        key_data_points = self._extract_key_data(segments)
        
        return EDI850Analysis(
            filename=os.path.basename(filepath),
            segment_counts=dict(segment_counts),
            segments=segments,
            total_segments=len(segments),
            header_segments=header_segments,
            line_item_segments=line_item_segments,
            total_line_items=total_line_items,
            key_data_points=key_data_points
        )

    def _extract_key_data(self, segments: List[SegmentInfo]) -> Dict[str, Any]:
        """Extract key data points from segments"""
        data = {}
        
        for segment in segments:
            if segment.tag == 'BEG':
                # Purchase Order Header
                elements = segment.elements
                if len(elements) > 3:
                    data['po_number'] = elements[3] if len(elements) > 3 else None
                    data['po_type'] = elements[2] if len(elements) > 2 else None
                    data['po_date'] = elements[5] if len(elements) > 5 else None
                    
            elif segment.tag == 'PO1':
                # Line Item
                elements = segment.elements
                if 'line_items' not in data:
                    data['line_items'] = []
                
                line_item = {
                    'line_number': elements[1] if len(elements) > 1 else None,
                    'quantity': elements[2] if len(elements) > 2 else None,
                    'unit_of_measure': elements[3] if len(elements) > 3 else None,
                    'unit_price': elements[4] if len(elements) > 4 else None,
                    'item_id': elements[7] if len(elements) > 7 else None
                }
                data['line_items'].append(line_item)
                
            elif segment.tag == 'N1':
                # Party Identification
                elements = segment.elements
                if len(elements) > 1:
                    qualifier = elements[1]
                    name = elements[2] if len(elements) > 2 else None
                    
                    if qualifier == 'BY':
                        data['buyer_name'] = name
                    elif qualifier == 'SE':
                        data['supplier_name'] = name
                    elif qualifier == 'ST':
                        data['ship_to_name'] = name
                        
            elif segment.tag == 'DTM':
                # Date/Time
                elements = segment.elements
                if len(elements) > 2:
                    qualifier = elements[1]
                    date_value = elements[2]
                    
                    if qualifier == '002':
                        data['delivery_date'] = date_value
                    elif qualifier == '010':
                        data['ship_date'] = date_value
                        
            elif segment.tag == 'AMT':
                # Monetary Amount
                elements = segment.elements
                if len(elements) > 2:
                    qualifier = elements[1]
                    amount = elements[2]
                    
                    if qualifier == 'TT':
                        data['total_amount'] = amount
                        
            elif segment.tag == 'CUR':
                # Currency
                elements = segment.elements
                if len(elements) > 2:
                    data['currency'] = elements[2]

        return data

    def analyze_directory(self, directory_path: str) -> Dict[str, EDI850Analysis]:
        """Analyze all EDI files in a directory"""
        analyses = {}
        
        if not os.path.exists(directory_path):
            print(f"Directory not found: {directory_path}")
            return analyses
            
        for filename in os.listdir(directory_path):
            filepath = os.path.join(directory_path, filename)
            
            if os.path.isfile(filepath):
                try:
                    analysis = self.parse_edi_file(filepath)
                    analyses[filename] = analysis
                    print(f"+ Analyzed: {filename}")
                except Exception as e:
                    print(f"- Error analyzing {filename}: {str(e)}")
                    
        return analyses

    def generate_summary_report(self, analyses: Dict[str, EDI850Analysis]) -> Dict[str, Any]:
        """Generate a comprehensive summary report"""
        if not analyses:
            return {"error": "No analyses provided"}
            
        # Aggregate statistics
        total_files = len(analyses)
        all_segment_counts = Counter()
        all_segments = []
        complexity_distribution = Counter()
        
        for analysis in analyses.values():
            for segment, count in analysis.segment_counts.items():
                all_segment_counts[segment] += count
            all_segments.extend([s.tag for s in analysis.segments])
            
            # Classify complexity
            if analysis.total_line_items <= 1:
                complexity = "Simple"
            elif analysis.total_line_items <= 5:
                complexity = "Medium"
            else:
                complexity = "Complex"
            complexity_distribution[complexity] += 1

        # Calculate parsing insights
        parsing_recommendations = self._generate_parsing_recommendations(all_segment_counts, analyses)
        
        summary = {
            "analysis_overview": {
                "total_files_analyzed": total_files,
                "unique_segments_found": len(all_segment_counts),
                "total_segments_processed": sum(all_segment_counts.values()),
                "complexity_distribution": dict(complexity_distribution)
            },
            "segment_frequency": dict(all_segment_counts.most_common()),
            "critical_segments_analysis": self._analyze_critical_segments(all_segment_counts),
            "parsing_recommendations": parsing_recommendations,
            "prompt_optimization_insights": self._generate_prompt_insights(analyses),
            "detailed_file_analysis": {
                filename: {
                    "total_segments": analysis.total_segments,
                    "line_items": analysis.total_line_items,
                    "key_segments": list(analysis.segment_counts.keys()),
                    "has_critical_data": self._check_critical_data(analysis)
                }
                for filename, analysis in analyses.items()
            }
        }
        
        return summary

    def _analyze_critical_segments(self, segment_counts: Counter) -> Dict[str, Any]:
        """Analyze critical segments for O2C process"""
        critical_analysis = {}
        
        # Define critical segments based on O2C process
        critical_segments = {
            'BEG': 'Purchase Order Header',
            'PO1': 'Line Item Details',
            'N1': 'Name/Address',
            'DTM': 'Date/Time Reference',
            'ITD': 'Terms of Sale',
            'AMT': 'Monetary Amount',
            'CTT': 'Transaction Totals'
        }
        
        for segment, description in critical_segments.items():
            count = segment_counts.get(segment, 0)
            critical_analysis[segment] = {
                "description": description,
                "total_occurrences": count,
                "appears_in_files": count > 0,
                "criticality": "HIGH" if segment in ['BEG', 'PO1'] else "MEDIUM"
            }
            
        return critical_analysis

    def _generate_parsing_recommendations(self, segment_counts: Counter, analyses: Dict[str, EDI850Analysis]) -> Dict[str, Any]:
        """Generate recommendations for parsing strategy"""
        recommendations = {
            "always_parse": [],
            "conditionally_parse": [],
            "optional_parse": [],
            "segment_priorities": {}
        }
        
        total_files = len(analyses)
        
        for segment, count in segment_counts.items():
            frequency = count / total_files if total_files > 0 else 0
            
            if frequency >= 0.8:  # Appears in 80%+ of files
                recommendations["always_parse"].append({
                    "segment": segment,
                    "description": self.segment_definitions.get(segment, "Unknown"),
                    "frequency": f"{frequency:.1%}"
                })
            elif frequency >= 0.3:  # Appears in 30-80% of files
                recommendations["conditionally_parse"].append({
                    "segment": segment,
                    "description": self.segment_definitions.get(segment, "Unknown"),
                    "frequency": f"{frequency:.1%}"
                })
            else:  # Appears in <30% of files
                recommendations["optional_parse"].append({
                    "segment": segment,
                    "description": self.segment_definitions.get(segment, "Unknown"),
                    "frequency": f"{frequency:.1%}"
                })
            
            # Set priority based on criticality and frequency
            critical_segments = ['BEG', 'PO1', 'N1', 'DTM', 'ITD', 'AMT', 'CTT']
            if segment in critical_segments:
                priority = "HIGH"
            elif frequency >= 0.5:
                priority = "MEDIUM"
            else:
                priority = "LOW"
                
            recommendations["segment_priorities"][segment] = priority
            
        # Sort by frequency
        recommendations["always_parse"].sort(key=lambda x: x["frequency"], reverse=True)
        recommendations["conditionally_parse"].sort(key=lambda x: x["frequency"], reverse=True)
        recommendations["optional_parse"].sort(key=lambda x: x["frequency"], reverse=True)
        
        return recommendations

    def _generate_prompt_insights(self, analyses: Dict[str, EDI850Analysis]) -> Dict[str, Any]:
        """Generate insights for prompt optimization"""
        insights = {
            "data_extraction_priorities": {},
            "common_data_patterns": {},
            "validation_requirements": {},
            "complexity_handling": {}
        }
        
        # Analyze data extraction priorities
        data_availability = defaultdict(int)
        
        for analysis in analyses.values():
            key_data = analysis.key_data_points
            for field in ['po_number', 'po_date', 'buyer_name', 'supplier_name', 'total_amount']:
                if key_data.get(field):
                    data_availability[field] += 1
        
        total_files = len(analyses)
        for field, count in data_availability.items():
            availability = count / total_files if total_files > 0 else 0
            insights["data_extraction_priorities"][field] = {
                "availability": f"{availability:.1%}",
                "priority": "HIGH" if availability >= 0.8 else "MEDIUM" if availability >= 0.4 else "LOW"
            }
        
        # Common patterns
        avg_line_items = sum(a.total_line_items for a in analyses.values()) / total_files if total_files > 0 else 0
        avg_segments = sum(a.total_segments for a in analyses.values()) / total_files if total_files > 0 else 0
        
        insights["common_data_patterns"] = {
            "average_line_items_per_po": round(avg_line_items, 1),
            "average_segments_per_file": round(avg_segments, 1),
            "most_common_segments": list(Counter([s for a in analyses.values() for s in a.segment_counts.keys()]).most_common(10))
        }
        
        return insights

    def _check_critical_data(self, analysis: EDI850Analysis) -> Dict[str, bool]:
        """Check if critical data points are present"""
        key_data = analysis.key_data_points
        
        return {
            "has_po_number": bool(key_data.get('po_number')),
            "has_po_date": bool(key_data.get('po_date')),
            "has_line_items": analysis.total_line_items > 0,
            "has_buyer_info": bool(key_data.get('buyer_name')),
            "has_amounts": bool(key_data.get('total_amount')),
            "has_delivery_info": bool(key_data.get('delivery_date'))
        }

def main():
    """Main function to run the analyzer"""
    if len(sys.argv) != 2:
        print("Usage: python edi_850_analyzer.py <directory_path>")
        sys.exit(1)
    
    directory_path = sys.argv[1]
    
    # Look for schema file in same directory as script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    schema_file = os.path.join(script_dir, "en-json.json")
    
    if not os.path.exists(schema_file):
        print(f"Warning: Schema file not found at {schema_file}")
        print("Looking for schema file in current directory...")
        schema_file = "en-json.json"
        if not os.path.exists(schema_file):
            print("Error: Could not find en-json.json schema file")
            sys.exit(1)
    
    analyzer = EDI850Analyzer(schema_file)
    print(f"Using schema file: {schema_file}")
    print(f"Loaded {len(analyzer.segment_definitions)} segment definitions from schema")
    print(f"Analyzing EDI 850 files in: {directory_path}")
    print("-" * 50)
    
    # Analyze all files
    analyses = analyzer.analyze_directory(directory_path)
    
    if not analyses:
        print("No EDI files found or analyzed successfully.")
        return
    
    print(f"\n+ Successfully analyzed {len(analyses)} files")
    print("-" * 50)
    
    # Generate summary report
    summary = analyzer.generate_summary_report(analyses)
    
    # Save detailed results
    output_file = "edi_850_analysis_report.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"+ Detailed report saved to: {output_file}")
    
    # Print summary to console
    print("\n" + "="*60)
    print("EDI 850 ANALYSIS SUMMARY")
    print("="*60)
    
    overview = summary["analysis_overview"]
    print(f"Files analyzed: {overview['total_files_analyzed']}")
    print(f"Unique segments: {overview['unique_segments_found']}")
    print(f"Total segments: {overview['total_segments_processed']}")
    
    print(f"\nComplexity Distribution:")
    for complexity, count in overview['complexity_distribution'].items():
        print(f"  {complexity}: {count} files")
    
    print(f"\nMost Common Segments:")
    for segment, count in list(summary["segment_frequency"].items())[:10]:
        description = analyzer.segment_definitions.get(segment, "Unknown")
        print(f"  {segment:4} ({description[:40]:40}): {count:3} times")
    
    print(f"\nCritical Segments Analysis:")
    for segment, info in summary["critical_segments_analysis"].items():
        status = "+" if info["appears_in_files"] else "-"
        print(f"  {status} {segment:4} ({info['description'][:35]:35}): {info['total_occurrences']} occurrences")
    
    print(f"\nParsing Recommendations:")
    always_parse = summary["parsing_recommendations"]["always_parse"]
    print(f"  Always parse ({len(always_parse)} segments): {', '.join([s['segment'] for s in always_parse[:5]])}")
    
    conditionally_parse = summary["parsing_recommendations"]["conditionally_parse"]
    print(f"  Conditionally parse ({len(conditionally_parse)} segments): {', '.join([s['segment'] for s in conditionally_parse[:5]])}")
    
    print(f"\nPrompt Optimization Insights:")
    patterns = summary["prompt_optimization_insights"]["common_data_patterns"]
    print(f"  Average line items per PO: {patterns['average_line_items_per_po']}")
    print(f"  Average segments per file: {patterns['average_segments_per_file']}")

if __name__ == "__main__":
    main()