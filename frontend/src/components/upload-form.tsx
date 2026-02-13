"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, FileText, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { uploadLog } from "@/lib/api";
import { formatFileSize } from "@/lib/fetch";
import { MAX_FILE_SIZE_BYTES } from "@/lib/constants";
import type { RunSummary } from "@/types/dbt";

interface UploadFormProps {
  onUploadComplete: (summary: RunSummary) => void;
}

export function UploadForm({ onUploadComplete }: UploadFormProps) {
  const [isUploading, setIsUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      setSelectedFile(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "text/plain": [".log", ".txt"],
      "application/json": [".json"],
    },
    maxFiles: 1,
    maxSize: MAX_FILE_SIZE_BYTES,
    onDropRejected: (rejections) => {
      const rejection = rejections[0];
      if (rejection?.errors?.[0]?.code === "file-too-large") {
        toast.error("File is too large. Maximum size is 50MB.");
      }
    },
  });

  const handleUpload = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    try {
      const summary = await uploadLog(selectedFile);
      toast.success(`Successfully parsed ${summary.test_results_count} test results`);
      onUploadComplete(summary);
      setSelectedFile(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to upload log file";
      toast.error(message, {
        description: "Please check the file format and try again.",
      });
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <Card className="w-full max-w-2xl mx-auto">
      <CardContent className="p-6">
        <div
          {...getRootProps()}
          className={`
            border-2 border-dashed rounded-lg p-8 text-center cursor-pointer
            transition-colors duration-200
            ${isDragActive ? "border-primary bg-primary/5" : "border-muted-foreground/25 hover:border-primary/50"}
          `}
        >
          <input {...getInputProps()} />
          <motion.div
            initial={{ scale: 1 }}
            animate={{ scale: isDragActive ? 1.05 : 1 }}
            className="flex flex-col items-center gap-4"
          >
            {selectedFile ? (
              <>
                <FileText className="h-12 w-12 text-primary" />
                <div>
                  <p className="font-medium">{selectedFile.name}</p>
                  <p className="text-sm text-muted-foreground">
                    {formatFileSize(selectedFile.size)}
                  </p>
                </div>
              </>
            ) : (
              <>
                <Upload className="h-12 w-12 text-muted-foreground" />
                <div>
                  <p className="font-medium">
                    {isDragActive
                      ? "Drop the file here"
                      : "Drag and drop a dbt log file"}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    or click to browse (.log, .txt, .json)
                  </p>
                </div>
              </>
            )}
          </motion.div>
        </div>

        {selectedFile && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-4 flex justify-center"
          >
            <Button onClick={handleUpload} disabled={isUploading} size="lg">
              {isUploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Processing...
                </>
              ) : (
                <>
                  <Upload className="h-4 w-4" />
                  Upload and Parse
                </>
              )}
            </Button>
          </motion.div>
        )}
      </CardContent>
    </Card>
  );
}
